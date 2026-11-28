import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0012_visual_templates"
down_revision = "0011_product_rules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    seeds = [
        (
            "meeting-evening",
            "meeting",
            "Вечер вдвоём",
            "Пойдём на свидание?",
            "\u0423 меня есть предложение. Давай проведём время вместе.",
            ["midnight", "rose", "cream"],
            "midnight",
            "invitation",
            "unfold",
        ),
        (
            "birthday-confetti",
            "birthday",
            "Праздничный сюрприз",
            "\u0421 днём рождения!",
            "Пусть сегодня будет много радости, улыбок и тёплых моментов.",
            ["peach", "lavender", "cream"],
            "peach",
            "greeting",
            "celebrate",
        ),
        (
            "spring-bloom",
            "spring",
            "Весенние цветы",
            "\u0421 8 Марта!",
            "Пусть эта весна принесёт тебе радость и вдохновение.",
            ["lavender", "sage", "rose"],
            "lavender",
            "greeting",
            "bloom",
        ),
    ]
    for slug, category, label, title, message, themes, default, mode, animation in seeds:
        content = json.dumps(
            {
                "label": label,
                "title": title,
                "message": message,
                "themes": themes,
                "default_theme": default,
                "mode": mode,
                "animation": animation,
            },
            ensure_ascii=False,
        )
        inserted = connection.execute(
            sa.text("""
            INSERT INTO templates (id, category_id, draft, revision, published_version, latest_version)
            SELECT :slug, id, CAST(:content AS jsonb), 1, 1, 1
            FROM template_categories WHERE id = :category
            ON CONFLICT (id) DO NOTHING RETURNING id
        """),
            {"slug": slug, "category": category, "content": content},
        ).scalar_one_or_none()
        if inserted is not None:
            connection.execute(
                sa.text("""
                INSERT INTO template_versions (template_id, version, content, created_at)
                VALUES (:slug, 1, CAST(:content AS jsonb), :now)
            """),
                {"slug": slug, "content": content, "now": datetime.now(UTC)},
            )


def downgrade() -> None:
    raise RuntimeError("Restore the pre-0012 backup; published templates may be referenced")
