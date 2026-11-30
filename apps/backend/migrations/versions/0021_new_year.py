"""Publish an independent winter greeting without changing existing templates."""

import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0021_new_year"
down_revision = "0020_support_telegram"
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind()
    db.execute(
        sa.text("""
            INSERT INTO template_categories (id, label, description, icon, enabled, sort_order, revision)
            VALUES ('new-year', :label, :description, 'gift', true, 3, 1)
            ON CONFLICT (id) DO NOTHING
        """),
        {"label": "Новый год", "description": "Зимнее поздравление \u0441 Новым годом"},
    )
    content = json.dumps(
        {
            "label": "Зимнее чудо",
            "title": "\u0421 Новым годом!",
            "message": "Пусть новый год принесёт счастье, тепло и много прекрасных моментов!",
            "themes": ["lavender", "midnight", "cream"],
            "default_theme": "lavender",
            "mode": "greeting",
            "animation": "celebrate",
            "background": {
                "effects": ["none", "snow", "stars", "sparkles"],
                "default": {
                    "effect": "snow",
                    "density": 2,
                    "speed": 2,
                    "opacity": 50,
                    "palette": "cool",
                },
                "max_density": 3,
                "max_speed": 3,
                "max_opacity": 80,
            },
        },
        ensure_ascii=False,
    )
    inserted = db.execute(
        sa.text("""
            INSERT INTO templates (id, category_id, draft, revision, published_version, latest_version)
            VALUES ('new-year', 'new-year', CAST(:content AS jsonb), 1, 1, 1)
            ON CONFLICT (id) DO NOTHING RETURNING id
        """),
        {"content": content},
    ).scalar_one_or_none()
    if inserted is not None:
        db.execute(
            sa.text("""
                INSERT INTO template_versions (template_id, version, content, created_at)
                VALUES ('new-year', 1, CAST(:content AS jsonb), :now)
            """),
            {"content": content, "now": datetime.now(UTC)},
        )


def downgrade() -> None:
    raise RuntimeError("Restore pre-0021 backup; published templates may be referenced")
