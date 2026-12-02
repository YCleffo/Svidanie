"""Store separate Stars prices and charge identifiers."""

import sqlalchemy as sa
from alembic import op

revision = "0027_stars_foundation"
down_revision = "0026_support_tickets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "stars_tariffs",
        sa.Column("product", sa.String(20), primary_key=True),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("amount_xtr", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("amount_xtr BETWEEN 1 AND 10000", name="ck_stars_amount"),
        sa.CheckConstraint(
            "product IN ('publication','edit','extend30','extend90','extend365')",
            name="ck_stars_product",
        ),
        sa.CheckConstraint("revision >= 1", name="ck_stars_revision"),
    )
    # Disabled placeholders, not a conversion from RUB or approved prices.
    op.bulk_insert(
        table,
        [
            {"product": product, "label": label, "amount_xtr": 1, "enabled": False, "revision": 1}
            for product, label in [
                ("publication", "Publication"),
                ("edit", "Additional edit"),
                ("extend30", "Extension 30 days"),
                ("extend90", "Extension 90 days"),
                ("extend365", "Extension 365 days"),
            ]
        ],
    )
    op.create_table(
        "stars_payments",
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("payment_orders.id"), primary_key=True),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
        sa.Column("invoice_payload", sa.String(64), nullable=False, unique=True),
        sa.Column("precheckout_id", sa.String(128), unique=True),
        sa.Column("charge_id", sa.String(255), unique=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.Column("refunded_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("stars_payments")
    op.drop_table("stars_tariffs")
