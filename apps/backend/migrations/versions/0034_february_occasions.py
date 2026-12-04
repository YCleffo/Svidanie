"""Publish independent February holiday templates."""

import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0034_february_occasions"
down_revision = "0033_landing_videos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind()
    seeds = [
        (
            "february-23",
            "23 Февраля",
            "Личное поздравление для него",
            "gift",
            "Тёплое поздравление",
            "\u0421 23 Февраля!",
            "Желаю тебе сил, радости и исполнения желаний!",
            ["navy", "olive", "cream", "midnight"],
            "navy",
            "stars",
        ),
        (
            "valentine",
            "День святого Валентина",
            "Романтическая валентинка на 14 февраля",
            "heart",
            "Валентинка",
            "\u0421 Днём святого Валентина!",
            "Ты делаешь каждый мой день особенным.",
            ["berry", "rose", "navy", "lavender", "midnight"],
            "berry",
            "hearts",
        ),
    ]
    for i, (
        slug,
        label,
        description,
        icon,
        name,
        title,
        message,
        themes,
        theme,
        effect,
    ) in enumerate(seeds):
        db.execute(
            sa.text("""INSERT INTO template_categories (id,label,description,icon,enabled,sort_order,revision)
                       VALUES (:id,:label,:description,:icon,true,:sort,1)
                       ON CONFLICT (id) DO NOTHING"""),
            {"id": slug, "label": label, "description": description, "icon": icon, "sort": 4 + i},
        )
        content = json.dumps(
            {
                "label": name,
                "title": title,
                "message": message,
                "themes": themes,
                "default_theme": theme,
                "mode": "greeting",
                "animation": "fade",
                "background": {
                    "effects": ["none", effect, "sparkles", "confetti"],
                    "default": {
                        "effect": effect,
                        "density": 2,
                        "speed": 2,
                        "opacity": 50,
                        "palette": "auto",
                    },
                },
            },
            ensure_ascii=False,
        )
        inserted = db.execute(
            sa.text("""INSERT INTO templates (id,category_id,draft,revision,published_version,latest_version)
                       VALUES (:id,:id,CAST(:content AS jsonb),1,1,1)
                       ON CONFLICT (id) DO NOTHING RETURNING id"""),
            {"id": slug, "content": content},
        ).scalar_one_or_none()
        if inserted is not None:
            db.execute(
                sa.text("""INSERT INTO template_versions (template_id,version,content,created_at)
                           VALUES (:id,1,CAST(:content AS jsonb),:now)"""),
                {"id": slug, "content": content, "now": datetime.now(UTC)},
            )


def downgrade() -> None:
    raise RuntimeError("Restore pre-0034 backup; published templates may be referenced")
