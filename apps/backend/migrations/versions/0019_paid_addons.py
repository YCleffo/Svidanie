"""Versioned add-on tariffs and durable per-order entitlements."""

import sqlalchemy as sa
from alembic import op

revision = "0019_paid_addons"
down_revision = "0018_community"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payment_orders",
        sa.Column("product", sa.String(20), nullable=False, server_default="publication"),
    )
    for name in ("extension_days", "edit_credits", "credits_used"):
        op.add_column(
            "payment_orders", sa.Column(name, sa.Integer(), nullable=False, server_default="0")
        )
    op.add_column(
        "payment_orders",
        sa.Column("benefits_revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_check_constraint(
        "ck_payment_product",
        "payment_orders",
        "product IN ('publication','edit','extend30','extend90','extend365')",
    )
    op.create_check_constraint(
        "ck_payment_credits",
        "payment_orders",
        "credits_used >= 0 AND credits_used <= edit_credits AND ((product='publication' AND extension_days=0 AND edit_credits=0) OR (product='edit' AND extension_days=0 AND edit_credits=1) OR (product='extend30' AND extension_days=30 AND edit_credits=1) OR (product='extend90' AND extension_days=90 AND edit_credits=2) OR (product='extend365' AND extension_days=365 AND edit_credits=4))",
    )
    op.drop_index("uq_payment_active_invitation", table_name="payment_orders")
    op.create_index(
        "uq_payment_active_invitation",
        "payment_orders",
        ["invitation_id"],
        unique=True,
        postgresql_where=sa.text(
            "product = 'publication' AND status IN ('creating','pending','succeeded','review')"
        ),
    )
    op.create_index(
        "uq_payment_pending_addon",
        "payment_orders",
        ["invitation_id"],
        unique=True,
        postgresql_where=sa.text(
            "product <> 'publication' AND status IN ('creating','pending','review')"
        ),
    )
    tariffs = sa.table(
        "payment_tariffs",
        sa.column("id", sa.Integer()),
        sa.column("label", sa.String()),
        sa.column("amount_minor", sa.Integer()),
        sa.column("enabled", sa.Boolean()),
        sa.column("revision", sa.Integer()),
    )
    op.bulk_insert(
        tariffs,
        [
            {
                "id": 2,
                "label": "Одна правка открытки",
                "amount_minor": 9900,
                "enabled": True,
                "revision": 1,
            },
            {
                "id": 3,
                "label": "Продление на 30 дней + 1 правка",
                "amount_minor": 39000,
                "enabled": True,
                "revision": 1,
            },
            {
                "id": 4,
                "label": "Продление на 90 дней + 2 правки",
                "amount_minor": 89000,
                "enabled": True,
                "revision": 1,
            },
            {
                "id": 5,
                "label": "Продление на 365 дней + 4 правки",
                "amount_minor": 149000,
                "enabled": True,
                "revision": 1,
            },
        ],
    )


def downgrade() -> None:
    raise RuntimeError("Restore verified pre-deployment backup; do not discard paid entitlements")
