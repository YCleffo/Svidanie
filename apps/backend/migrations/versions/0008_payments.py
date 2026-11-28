import sqlalchemy as sa
from alembic import op

revision = "0008_payments"
down_revision = "0007_invitations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tariffs = op.create_table(
        "payment_tariffs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
    )
    op.execute(
        tariffs.insert().values(
            id=1, label="Публикация открытки", amount_minor=29900, enabled=True, revision=1
        )
    )
    op.create_table(
        "payment_orders",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("invitation_id", sa.Uuid(), nullable=False),
        sa.Column("creator_id", sa.Uuid(), nullable=False),
        sa.Column("invitation_revision", sa.Integer(), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("shop_id", sa.String(64), nullable=False),
        sa.Column("return_url", sa.String(512), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("provider_id", sa.Uuid(), unique=True),
        sa.Column("confirmation_url", sa.String(2048)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("invitation_id", "creator_id", "status"):
        op.create_index("ix_payment_orders_" + column, "payment_orders", [column])
    op.create_index(
        "uq_payment_active_invitation",
        "payment_orders",
        ["invitation_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('creating','pending','succeeded','review')"),
    )


def downgrade() -> None:
    op.drop_table("payment_orders")
    op.drop_table("payment_tariffs")
