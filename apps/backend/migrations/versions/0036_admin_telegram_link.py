"""Link an administrator to a confirmed Telegram identity."""

import sqlalchemy as sa
from alembic import op

revision = "0036_admin_telegram_link"
down_revision = "0035_hidden_video_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("telegram_id", sa.BigInteger(), nullable=True))
    op.add_column("accounts", sa.Column("telegram_username", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_accounts_telegram_id", "accounts", ["telegram_id"])
    op.create_table(
        "admin_telegram_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "account_id",
            sa.Uuid(),
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "session_hash",
            sa.String(64),
            sa.ForeignKey("auth_sessions.token_hash", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_id", sa.BigInteger(), nullable=True),
        sa.Column("candidate_username", sa.String(64), nullable=True),
    )
    op.create_index(
        "ix_admin_telegram_challenges_expires_at", "admin_telegram_challenges", ["expires_at"]
    )
    op.create_index(
        "ix_admin_telegram_challenges_session_hash", "admin_telegram_challenges", ["session_hash"]
    )


def downgrade() -> None:
    op.drop_table("admin_telegram_challenges")
    op.drop_constraint("uq_accounts_telegram_id", "accounts", type_="unique")
    op.drop_column("accounts", "telegram_username")
    op.drop_column("accounts", "telegram_id")
