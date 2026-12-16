"""Backfill crossed-out old prices for existing tariffs."""

from alembic import op

revision = "0053_backfill_tariff_old_prices"
down_revision = "0052_tariff_old_prices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE payment_tariffs SET old_amount_minor = amount_minor * 2 WHERE old_amount_minor IS NULL"
    )
    op.execute(
        "UPDATE stars_tariffs SET old_amount_xtr = amount_xtr * 2 "
        "WHERE old_amount_xtr IS NULL AND amount_xtr < 10000"
    )


def downgrade() -> None:
    pass
