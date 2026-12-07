"""Persist encrypted merchant credentials separately from deployment policy."""

import sqlalchemy as sa
from alembic import op

revision = "0038_payment_credentials"
down_revision = "0037_stars_tariff_defaults"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payment_provider_credentials",
        sa.Column("mode", sa.String(20), primary_key=True),
        sa.Column("shop_id", sa.String(64), nullable=False),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("payment_provider_credentials")
