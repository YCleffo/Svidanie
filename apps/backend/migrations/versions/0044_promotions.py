"""Versioned publication discounts and immutable order price snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "0044_promotions"
down_revision = "0043_visual_presets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "promotions",
        sa.Column("code", sa.String(32), primary_key=True),
        sa.Column("percent", sa.Integer(), nullable=False),
        sa.Column("max_uses", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(4), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "percent BETWEEN 1 AND 90 AND max_uses BETWEEN 1 AND 100000 AND scope IN ('live','test') AND revision >= 0",
            name="ck_promotion_limits",
        ),
    )
    op.add_column(
        "payment_orders",
        sa.Column("promo_code", sa.String(32), sa.ForeignKey("promotions.code"), nullable=True),
    )
    op.add_column("payment_orders", sa.Column("original_amount_minor", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_payment_promo",
        "payment_orders",
        "(promo_code IS NULL AND original_amount_minor IS NULL) OR (promo_code IS NOT NULL AND original_amount_minor IS NOT NULL AND product = 'publication' AND original_amount_minor > amount_minor)",
    )
    op.create_index(
        "ix_payment_orders_promo_creator", "payment_orders", ["promo_code", "creator_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_payment_orders_promo_creator", table_name="payment_orders")
    op.drop_constraint("ck_payment_promo", "payment_orders", type_="check")
    op.drop_column("payment_orders", "original_amount_minor")
    op.drop_column("payment_orders", "promo_code")
    op.drop_table("promotions")
