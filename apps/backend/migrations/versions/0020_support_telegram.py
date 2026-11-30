"""Optional public Telegram support username."""

import sqlalchemy as sa
from alembic import op

revision = "0020_support_telegram"
down_revision = "0019_paid_addons"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("platform_branding", sa.Column("support_telegram", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("platform_branding", "support_telegram")
