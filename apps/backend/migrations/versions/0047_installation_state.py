"""Persist mandatory production installation and encrypted Telegram configuration."""

import sqlalchemy as sa
from alembic import op

revision = "0047_installation_state"
down_revision = "0046_premium_publication"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "installation_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payments_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("telegram_ciphertext", sa.Text(), nullable=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=True),
        sa.Column("telegram_username", sa.String(32), nullable=True),
        sa.Column("telegram_revision", sa.Integer(), nullable=False),
        sa.Column("bot_ready_revision", sa.Integer(), nullable=False),
        sa.Column("bot_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_installation_singleton"),
    )
    op.execute(
        sa.text(
            "INSERT INTO installation_state (id,telegram_revision,bot_ready_revision) VALUES (1,0,0)"
        )
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT 1 FROM installation_state WHERE completed_at IS NOT NULL OR telegram_ciphertext IS NOT NULL"
            )
        )
        .first()
        is not None
    ):
        raise RuntimeError("Cannot discard configured installation")
    op.drop_table("installation_state")
