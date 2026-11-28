import sqlalchemy as sa
from alembic import op

revision = "0011_product_rules"
down_revision = "0010_invitation_attachments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("invitations", sa.Column("expires_at", sa.DateTime(timezone=True)))
    op.execute("""
        UPDATE invitations i SET expires_at = COALESCE(
            (SELECT max(p.updated_at) FROM payment_orders p
             WHERE p.invitation_id = i.id AND p.status = 'succeeded'),
            i.created_at
        ) + interval '720 hours'
        WHERE i.status IN ('published', 'revoked')
    """)
    op.execute("UPDATE templates SET draft = draft - 'fields'")
    op.execute("UPDATE template_versions SET content = content - 'fields'")
    op.execute("""
        UPDATE invitations SET
            snapshot = jsonb_set(snapshot, '{template}', (snapshot->'template') - 'fields'),
            content = content - 'fields' - 'choice_options' - 'question' - 'accepted_message'
    """)
    op.execute("""
        UPDATE payment_tariffs SET amount_minor = 40000, revision = revision + 1
        WHERE id = 1 AND amount_minor = 29900
    """)


def downgrade() -> None:
    # Removed configurable scenarios cannot be reconstructed from normalized data.
    # Restore a pre-upgrade backup instead of a lossy rollback.
    raise RuntimeError("Restore the pre-0011 database backup to downgrade")
