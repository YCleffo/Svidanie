"""Add persistent notification preferences and outbox."""

import sqlalchemy as sa
from alembic import op

revision = "0023_telegram_notifications"
down_revision = "0022_telegram_session"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "creators",
        sa.Column("telegram_notifications", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "telegram_notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "creator_id",
            sa.Uuid(),
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_key", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("invitation_id", sa.Uuid(), sa.ForeignKey("invitations.id", ondelete="CASCADE")),
        sa.Column("expected_expiry", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("outcome", sa.String(20)),
        sa.UniqueConstraint("creator_id", "event_key", name="uq_telegram_event"),
    )
    op.create_index(
        "ix_telegram_notifications_creator_id", "telegram_notifications", ["creator_id"]
    )
    op.create_index(
        "ix_telegram_notifications_available_at", "telegram_notifications", ["available_at"]
    )


def downgrade() -> None:
    op.drop_table("telegram_notifications")
    op.drop_column("creators", "telegram_notifications")
