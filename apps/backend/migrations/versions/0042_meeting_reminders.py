"""Persist optional meeting reminders."""

import sqlalchemy as sa
from alembic import op

revision = "0042_meeting_reminders"
down_revision = "0041_meeting_agreement"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "meeting_reminders",
        sa.Column(
            "invitation_id",
            sa.Uuid(),
            sa.ForeignKey("invitations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("meeting_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lead_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
    )
    op.create_index(
        "ix_meeting_reminders_status_available", "meeting_reminders", ["status", "available_at"]
    )


def downgrade() -> None:
    op.drop_table("meeting_reminders")
