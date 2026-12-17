"""Store admin-defined custom legal document variables."""

import sqlalchemy as sa
from alembic import op

revision = "0054_legal_custom_variables"
down_revision = "0053_backfill_tariff_old_prices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_custom_variables",
        sa.Column("token", sa.String(32), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("Downgrading would discard custom legal variables")
