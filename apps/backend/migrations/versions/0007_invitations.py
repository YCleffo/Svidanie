import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007_invitations"
down_revision = "0006_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invitations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("creator_id", sa.Uuid(), sa.ForeignKey("creators.id"), nullable=False),
        sa.Column("template_id", sa.String(64), nullable=False),
        sa.Column("template_version", sa.Integer(), nullable=False),
        sa.Column("snapshot", JSONB(), nullable=False),
        sa.Column("content", JSONB(), nullable=False),
        sa.Column("media_id", sa.Uuid(), sa.ForeignKey("media_assets.id", ondelete="RESTRICT")),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("token", sa.String(64), unique=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True)),
        sa.Column("response", JSONB(none_as_null=True)),
        sa.Column("responded_at", sa.DateTime(timezone=True)),
        sa.Column("notified_at", sa.DateTime(timezone=True)),
        sa.Column("notify_attempts", sa.Integer(), nullable=False),
        sa.Column("notify_after", sa.DateTime(timezone=True)),
    )
    for column in ("creator_id", "media_id", "status"):
        op.create_index("ix_invitations_" + column, "invitations", [column])


def downgrade() -> None:
    op.drop_table("invitations")
