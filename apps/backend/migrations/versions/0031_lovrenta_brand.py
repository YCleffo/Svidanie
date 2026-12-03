"""Rebrand the current public identity; retain historical revisions and identifiers."""

import re
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "0031_lovrenta_brand"
down_revision = "0030_meeting_styles"
branch_labels = None
depends_on = None


def rename_text(value: str) -> str:
    # Preserve the actual cookie identifier documented for existing browsers.
    value = value.replace("loventra_cookie_choice_v1", "__LEGACY_COOKIE__")
    value = re.sub(r"loventra\.(?:example|ru)", "lovrenta.ru", value, flags=re.I)
    value = re.sub(
        r"loventra",
        lambda m: (
            "LOVRENTA"
            if m.group().isupper()
            else "Lovrenta"
            if m.group()[0].isupper()
            else "lovrenta"
        ),
        value,
        flags=re.I,
    )
    return value.replace("__LEGACY_COOKIE__", "loventra_cookie_choice_v1")


def upgrade() -> None:
    db = op.get_bind()
    db.execute(
        sa.text("""
        UPDATE platform_branding SET
            name = CASE WHEN name IS NULL OR lower(name) = 'loventra' THEN 'Lovrenta' ELSE name END,
            seo_title = CASE WHEN seo_title IS NULL THEN 'Lovrenta' ELSE regexp_replace(seo_title, 'loventra', 'Lovrenta', 'gi') END,
            description = regexp_replace(description, 'loventra', 'Lovrenta', 'gi'),
            logo_url = CASE WHEN logo_url IS NULL OR logo_url = '/brand/loventra.svg' THEN '/brand/lovrenta.svg' ELSE logo_url END,
            favicon_url = CASE WHEN favicon_url IS NULL OR favicon_url = '/brand/loventra.svg' THEN '/brand/lovrenta.svg' ELSE favicon_url END,
            revision = revision + 1,
            updated_at = now()
        WHERE id = 1
    """)
    )
    # Published legal documents are immutable. If a custom current version
    # contains the old spelling, create a successor; never alter legal terms.
    now = datetime.now(UTC)
    rows = (
        db.execute(
            sa.text("""
        SELECT DISTINCT ON (slug) slug, title, notice, body
        FROM legal_revisions
        WHERE published_at IS NOT NULL AND effective_on <= :today
        ORDER BY slug, effective_on DESC, published_at DESC, id DESC
    """),
            {"today": now.date()},
        )
        .mappings()
        .all()
    )
    for row in rows:
        renamed = {key: rename_text(row[key]) for key in ("title", "notice", "body")}
        if all(renamed[key] == row[key] for key in renamed):
            continue
        db.execute(
            sa.text("""
            INSERT INTO legal_revisions
                (id, slug, title, notice, body, effective_on, created_at, published_at)
            VALUES (:id, :slug, :title, :notice, :body, :today, :now, :now)
        """),
            {**renamed, "id": uuid4(), "slug": row["slug"], "today": now.date(), "now": now},
        )


def downgrade() -> None:
    # Published revisions and customized branding must not be overwritten.
    pass
