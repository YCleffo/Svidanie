"""Configure landing demo videos per occasion."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0033_landing_videos"
down_revision = "0032_transparent_logo"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "platform_branding",
        sa.Column(
            "landing_videos",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text(
                """'{"meeting":"/demos/meeting.mp4","birthday":"/demos/birthday.mp4","spring":"/demos/spring.mp4"}'::jsonb"""
            ),
        ),
    )


def downgrade() -> None:
    op.drop_column("platform_branding", "landing_videos")
