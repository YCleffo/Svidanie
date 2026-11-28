import sqlalchemy as sa
from alembic import op

revision = "0004_identity"
down_revision = "0003_admin_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "creators",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("username", sa.String(64)),
    )
    op.create_table(
        "creator_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "creator_id",
            sa.Uuid(),
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_creator_sessions_creator_id", "creator_sessions", ["creator_id"])
    op.create_index("ix_creator_sessions_expires_at", "creator_sessions", ["expires_at"])
    op.create_table(
        "telegram_login_challenges",
        sa.Column("code_hash", sa.String(64), primary_key=True),
        sa.Column("browser_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("creator_id", sa.Uuid(), sa.ForeignKey("creators.id", ondelete="CASCADE")),
    )
    op.create_index(
        "ix_telegram_login_challenges_expires_at", "telegram_login_challenges", ["expires_at"]
    )
    op.create_table(
        "telegram_init_replays",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_telegram_init_replays_expires_at", "telegram_init_replays", ["expires_at"])


def downgrade() -> None:
    for name in (
        "telegram_init_replays",
        "telegram_login_challenges",
        "creator_sessions",
        "creators",
    ):
        op.drop_table(name)
