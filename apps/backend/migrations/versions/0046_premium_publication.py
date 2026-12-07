"""Versioned Premium publication tariffs and immutable purchased benefits."""

import sqlalchemy as sa
from alembic import op

revision = "0046_premium_publication"
down_revision = "0045_gift_certificates"
branch_labels = None
depends_on = None

OLD_CREDITS = "credits_used >= 0 AND credits_used <= edit_credits AND ((product IN ('publication','gift_certificate') AND extension_days=0 AND edit_credits=0) OR (product='edit' AND extension_days=0 AND edit_credits=1) OR (product='extend30' AND extension_days=30 AND edit_credits=1) OR (product='extend90' AND extension_days=90 AND edit_credits=2) OR (product='extend365' AND extension_days=365 AND edit_credits=4))"
NEW_CREDITS = "credits_used >= 0 AND credits_used <= edit_credits AND ((publication_tier='premium' AND product='publication' AND extension_days=90 AND edit_credits=3) OR (publication_tier='standard' AND ((product IN ('publication','gift_certificate') AND extension_days=0 AND edit_credits=0) OR (product='edit' AND extension_days=0 AND edit_credits=1) OR (product='extend30' AND extension_days=30 AND edit_credits=1) OR (product='extend90' AND extension_days=90 AND edit_credits=2) OR (product='extend365' AND extension_days=365 AND edit_credits=4))))"
STARS_PRODUCTS = "product IN ('publication','edit','extend30','extend90','extend365')"


def upgrade() -> None:
    op.add_column(
        "payment_orders",
        sa.Column("publication_tier", sa.String(8), server_default="standard", nullable=False),
    )
    op.drop_constraint("ck_payment_credits", "payment_orders", type_="check")
    op.create_check_constraint("ck_payment_credits", "payment_orders", NEW_CREDITS)
    op.drop_constraint("ck_stars_product", "stars_tariffs", type_="check")
    op.create_check_constraint(
        "ck_stars_product",
        "stars_tariffs",
        STARS_PRODUCTS.replace("'extend365'", "'extend365','premium'"),
    )
    op.execute(
        sa.text(
            "INSERT INTO payment_tariffs (id,label,amount_minor,enabled,revision) VALUES (6,'Premium',79000,false,1)"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO stars_tariffs (product,label,amount_xtr,enabled,revision) VALUES ('premium','Premium',400,false,1)"
        )
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(sa.text("SELECT 1 FROM payment_orders WHERE publication_tier='premium' LIMIT 1"))
        .first()
        is not None
    ):
        raise RuntimeError("Cannot downgrade while Premium orders exist")
    op.execute(sa.text("DELETE FROM payment_tariffs WHERE id=6"))
    op.execute(sa.text("DELETE FROM stars_tariffs WHERE product='premium'"))
    op.drop_constraint("ck_stars_product", "stars_tariffs", type_="check")
    op.create_check_constraint("ck_stars_product", "stars_tariffs", STARS_PRODUCTS)
    op.drop_constraint("ck_payment_credits", "payment_orders", type_="check")
    op.create_check_constraint("ck_payment_credits", "payment_orders", OLD_CREDITS)
    op.drop_column("payment_orders", "publication_tier")
