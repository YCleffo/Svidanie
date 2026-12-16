"""Add crossed-out old prices to ruble and Stars tariffs."""

import sqlalchemy as sa
from alembic import op

revision = "0052_tariff_old_prices"
down_revision = "0051_creator_review_access"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payment_tariffs", sa.Column("old_amount_minor", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_tariff_old_amount",
        "payment_tariffs",
        "old_amount_minor IS NULL OR old_amount_minor > amount_minor",
    )
    op.add_column("stars_tariffs", sa.Column("old_amount_xtr", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_stars_old_amount",
        "stars_tariffs",
        "old_amount_xtr IS NULL OR (old_amount_xtr > amount_xtr AND old_amount_xtr <= 10000)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_stars_old_amount", "stars_tariffs", type_="check")
    op.drop_column("stars_tariffs", "old_amount_xtr")
    op.drop_constraint("ck_tariff_old_amount", "payment_tariffs", type_="check")
    op.drop_column("payment_tariffs", "old_amount_minor")
