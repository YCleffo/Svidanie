"""Record the authenticated Mini App session source."""

import sqlalchemy as sa
from alembic import op

revision = "0022_telegram_session"
down_revision = "0021_new_year"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "creator_sessions",
        sa.Column("miniapp", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("creator_sessions", "miniapp")
