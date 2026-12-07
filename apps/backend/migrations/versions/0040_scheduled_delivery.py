"""Persist consent-based scheduled Telegram delivery."""

import sqlalchemy as sa
from alembic import op

revision = "0040_scheduled_delivery"
down_revision = "0039_query_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scheduled_deliveries",
        sa.Column(
            "invitation_id",
            sa.Uuid(),
            sa.ForeignKey("invitations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("send_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("consent_hash", sa.String(64), unique=True),
        sa.Column("recipient_id", sa.BigInteger()),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_scheduled_deliveries_status_available",
        "scheduled_deliveries",
        ["status", "available_at"],
    )


def downgrade() -> None:
    op.drop_table("scheduled_deliveries")
