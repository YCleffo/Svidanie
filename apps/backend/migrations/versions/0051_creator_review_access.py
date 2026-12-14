"""Allow expiring review credentials for creators without a Telegram account."""

import sqlalchemy as sa
from alembic import op

revision = "0051_creator_review_access"
down_revision = "0050_commercial_legal"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("creators", "telegram_id", existing_type=sa.BigInteger(), nullable=True)
    op.add_column("creators", sa.Column("review_login", sa.String(64)))
    op.add_column("creators", sa.Column("review_password_hash", sa.String(255)))
    op.add_column("creators", sa.Column("review_expires_at", sa.DateTime(timezone=True)))
    op.create_unique_constraint("creators_review_login_key", "creators", ["review_login"])
    op.create_check_constraint(
        "ck_creators_review_without_telegram",
        "creators",
        "review_login IS NULL OR telegram_id IS NULL",
    )


def downgrade() -> None:
    raise RuntimeError("Downgrading would invalidate creators without Telegram accounts")
