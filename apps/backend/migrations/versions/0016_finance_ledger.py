"""Append-only verified payment and refund ledger."""

import sqlalchemy as sa
from alembic import op

revision = "0016_finance_ledger"
down_revision = "0015_loventra_brand"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "finance_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("payment_orders.id"), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("cumulative_minor", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('capture','refund')", name="ck_finance_kind"),
        sa.CheckConstraint(
            "amount_minor > 0 AND cumulative_minor >= amount_minor", name="ck_finance_amount"
        ),
        sa.UniqueConstraint("order_id", "kind", "cumulative_minor", name="uq_finance_event"),
    )
    op.create_index("ix_finance_events_order_id", "finance_events", ["order_id"])
    op.create_index("ix_finance_events_created_at", "finance_events", ["created_at"])
    op.create_index(
        "uq_finance_capture",
        "finance_events",
        ["order_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'capture'"),
    )
    op.execute("""
        INSERT INTO finance_events(id, order_id, kind, mode, amount_minor, cumulative_minor, source, created_at)
        SELECT id, id, 'capture', mode, amount_minor, amount_minor, 'historical', updated_at
        FROM payment_orders WHERE status = 'succeeded'
    """)
    op.execute("""
        CREATE FUNCTION finance_events_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Finance events are append-only'; END; $$;
    """)
    op.execute("""
        CREATE TRIGGER finance_events_immutable BEFORE UPDATE OR DELETE ON finance_events
        FOR EACH ROW EXECUTE FUNCTION finance_events_immutable()
    """)


def downgrade() -> None:
    raise RuntimeError("Restore verified pre-0016 backup; financial history must be preserved")
