"""Private reusable visual presets."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0043_visual_presets"
down_revision = "0042_meeting_reminders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "visual_presets",
        sa.Column(
            "creator_id",
            sa.Uuid(),
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("template_id", sa.String(64), nullable=False),
        sa.Column("theme", sa.String(20), nullable=False),
        sa.Column("background", postgresql.JSONB(), nullable=False),
        sa.Column("opening_effect", sa.String(20), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("visual_presets")
