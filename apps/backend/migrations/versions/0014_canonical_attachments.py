import sqlalchemy as sa
from alembic import op

revision = "0014_canonical_attachments"
down_revision = "0013_ambient_backgrounds"
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind()
    duplicate = db.execute(
        sa.text("""
        SELECT count(*) FROM invitations i JOIN invitation_attachments a
        ON a.invitation_id = i.id AND a.media_id = i.media_id
    """)
    ).scalar_one()
    if duplicate:
        raise RuntimeError("Duplicate legacy attachments; inspect before migration")
    before = db.execute(
        sa.text("""
        SELECT (SELECT count(*) FROM invitations WHERE media_id IS NOT NULL)
             + (SELECT count(*) FROM invitation_attachments)
    """)
    ).scalar_one()
    op.drop_constraint("ck_invitation_attachment_position", "invitation_attachments", type_="check")
    op.create_check_constraint(
        "ck_invitation_attachment_position", "invitation_attachments", "position BETWEEN 0 AND 4"
    )
    db.execute(
        sa.text("""
        INSERT INTO invitation_attachments (invitation_id, media_id, position)
        SELECT id, media_id, 0 FROM invitations WHERE media_id IS NOT NULL
    """)
    )
    after = db.execute(sa.text("SELECT count(*) FROM invitation_attachments")).scalar_one()
    if before != after:
        raise RuntimeError("Attachment count mismatch")
    op.drop_index("ix_invitations_media_id", table_name="invitations")
    op.drop_column("invitations", "media_id")


def downgrade() -> None:
    raise RuntimeError("Restore the verified pre-0014 backup")
