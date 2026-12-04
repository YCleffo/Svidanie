"""Switch bundled branding assets without overriding custom URLs."""

import sqlalchemy as sa
from alembic import op

revision = "0032_transparent_logo"
down_revision = "0031_lovrenta_brand"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text("""
        UPDATE platform_branding SET
            logo_url = CASE WHEN logo_url IN ('/brand/lovrenta.svg', '/brand/loventra.svg')
                THEN '/brand/Lovrenta-transparent.svg' ELSE logo_url END,
            favicon_url = CASE WHEN favicon_url IN ('/brand/lovrenta.svg', '/brand/loventra.svg')
                THEN '/brand/Lovrenta-transparent.svg' ELSE favicon_url END,
            revision = revision + 1,
            updated_at = now()
        WHERE logo_url IN ('/brand/lovrenta.svg', '/brand/loventra.svg')
           OR favicon_url IN ('/brand/lovrenta.svg', '/brand/loventra.svg')
    """)
    )


def downgrade() -> None:
    # Preserve customized settings and the current public identity.
    pass
