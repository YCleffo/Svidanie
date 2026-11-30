"""Set the Loventra brand without overwriting configured custom values."""

from alembic import op

revision = "0015_loventra_brand"
down_revision = "0014_canonical_attachments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE platform_branding SET
            name = COALESCE(name, 'Loventra'),
            logo_url = COALESCE(logo_url, '/brand/loventra.svg'),
            favicon_url = COALESCE(favicon_url, '/brand/loventra.svg'),
            seo_title = COALESCE(seo_title, 'Loventra'),
            revision = revision + 1,
            updated_at = now()
        WHERE id = 1 AND (
            name IS NULL OR logo_url IS NULL OR favicon_url IS NULL OR seo_title IS NULL
        )
    """)


def downgrade() -> None:
    # Branding settings may have been edited since upgrade. Preserve them.
    pass
