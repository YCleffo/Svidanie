"""Persist optional meeting agreement independently of the original reply."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0041_meeting_agreement"
down_revision = "0040_scheduled_delivery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "invitations",
        sa.Column("meeting_agreement", postgresql.JSONB(none_as_null=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("invitations", "meeting_agreement")
