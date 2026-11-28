import sqlalchemy as sa
from alembic import op

revision = "0010_invitation_attachments"
down_revision = "0009_invitation_access"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invitation_attachments",
        sa.Column(
            "invitation_id",
            sa.Uuid(),
            sa.ForeignKey("invitations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "media_id",
            sa.Uuid(),
            sa.ForeignKey("media_assets.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("invitation_id", "position"),
        sa.CheckConstraint("position BETWEEN 1 AND 4", name="ck_invitation_attachment_position"),
    )
    op.create_index("ix_invitation_attachments_media_id", "invitation_attachments", ["media_id"])


def downgrade() -> None:
    op.drop_table("invitation_attachments")
