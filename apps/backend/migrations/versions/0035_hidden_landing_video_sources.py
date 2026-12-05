"""Keep custom sources for disabled landing videos."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0035_hidden_video_sources"
down_revision = "0034_february_occasions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "platform_branding",
        sa.Column(
            "hidden_landing_video_sources", JSONB(), nullable=False, server_default=sa.text("'{}'")
        ),
    )


def downgrade() -> None:
    op.drop_column("platform_branding", "hidden_landing_video_sources")
