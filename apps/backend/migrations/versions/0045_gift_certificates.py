"""Prepaid publication certificates with independent payer and recipient."""

import sqlalchemy as sa
from alembic import op

revision = "0045_gift_certificates"
down_revision = "0044_promotions"
branch_labels = None
depends_on = None

PRODUCTS = "product IN ('publication','edit','extend30','extend90','extend365')"
CREDITS = "credits_used >= 0 AND credits_used <= edit_credits AND ((product='publication' AND extension_days=0 AND edit_credits=0) OR (product='edit' AND extension_days=0 AND edit_credits=1) OR (product='extend30' AND extension_days=30 AND edit_credits=1) OR (product='extend90' AND extension_days=90 AND edit_credits=2) OR (product='extend365' AND extension_days=365 AND edit_credits=4))"


def upgrade() -> None:
    op.alter_column("payment_orders", "invitation_id", existing_type=sa.Uuid(), nullable=True)
    op.drop_constraint("ck_payment_product", "payment_orders", type_="check")
    op.drop_constraint("ck_payment_credits", "payment_orders", type_="check")
    op.create_check_constraint(
        "ck_payment_product",
        "payment_orders",
        PRODUCTS.replace("'extend365'", "'extend365','gift_certificate'"),
    )
    op.create_check_constraint(
        "ck_payment_credits",
        "payment_orders",
        CREDITS.replace("product='publication'", "product IN ('publication','gift_certificate')"),
    )
    op.create_check_constraint(
        "ck_payment_target",
        "payment_orders",
        "(product = 'gift_certificate' AND invitation_id IS NULL AND invitation_revision = 0) OR (product <> 'gift_certificate' AND invitation_id IS NOT NULL)",
    )
    op.create_table(
        "gift_certificates",
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("payment_orders.id"), primary_key=True),
        sa.Column("test_environment", sa.Boolean(), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=True, unique=True),
        sa.Column("redeemed_invitation_id", sa.Uuid(), nullable=True, unique=True),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(redeemed_invitation_id IS NULL AND redeemed_at IS NULL) OR (redeemed_invitation_id IS NOT NULL AND redeemed_at IS NOT NULL)",
            name="ck_gift_redemption",
        ),
    )


def downgrade() -> None:
    # Do not destroy purchased certificates or financial history.
    if (
        op.get_bind()
        .execute(sa.text("SELECT 1 FROM payment_orders WHERE product='gift_certificate' LIMIT 1"))
        .first()
        is not None
    ):
        raise RuntimeError("Cannot downgrade while certificate orders exist")
    op.drop_table("gift_certificates")
    op.drop_constraint("ck_payment_target", "payment_orders", type_="check")
    op.drop_constraint("ck_payment_product", "payment_orders", type_="check")
    op.drop_constraint("ck_payment_credits", "payment_orders", type_="check")
    op.create_check_constraint("ck_payment_product", "payment_orders", PRODUCTS)
    op.create_check_constraint("ck_payment_credits", "payment_orders", CREDITS)
    op.alter_column("payment_orders", "invitation_id", existing_type=sa.Uuid(), nullable=False)
