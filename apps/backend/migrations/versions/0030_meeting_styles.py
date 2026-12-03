"""Publish six additional meeting styles without editing existing cards."""

from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0030_meeting_styles"
down_revision = "0029_meeting_balloons"
branch_labels = None
depends_on = None

STYLES = [
    (
        "meeting-romance",
        "Романтика",
        "Приготовлено кое-что особенное для тебя",
        "Давай проведём время только вдвоём.",
        "rose",
        "hearts",
        "warm",
        "fade",
    ),
    (
        "meeting-moonlight",
        "Под звёздами",
        "Проведём этот вечер вместе?",
        "Хочу увидеть тебя под звёздным небом.",
        "midnight",
        "stars",
        "gold",
        "unfold",
    ),
    (
        "meeting-golden",
        "Золотой час",
        "Особенный момент для нас",
        "Пусть этот день станет нашим маленьким воспоминанием.",
        "cream",
        "sparkles",
        "gold",
        "fade",
    ),
    (
        "meeting-lavender",
        "Лавандовая нежность",
        "Есть кое-что для тебя",
        "Хочу провести уютный вечер вместе.",
        "lavender",
        "snow",
        "pastel",
        "unfold",
    ),
    (
        "meeting-sage",
        "Лёгкость",
        "Составишь мне компанию?",
        "Давай отложим дела, просто побудем вместе.",
        "sage",
        "bubbles",
        "pastel",
        "fade",
    ),
    (
        "meeting-surprise",
        "Маленький праздник",
        "Тебя ждёт сюрприз!",
        "Хочу, чтобы сегодня мы вместе запомнили ещё один счастливый день.",
        "peach",
        "balloons",
        "rainbow",
        "celebrate",
    ),
]


def upgrade() -> None:
    db = op.get_bind()
    if not db.execute(sa.text("SELECT 1 FROM template_categories WHERE id = 'meeting'")).scalar():
        return
    for slug, label, title, message, theme, effect, palette, animation in STYLES:
        content = {
            "label": label,
            "title": title,
            "message": message,
            "themes": [
                theme,
                *[
                    t
                    for t in ("rose", "sage", "cream", "midnight", "lavender", "peach")
                    if t != theme
                ],
            ],
            "default_theme": theme,
            "mode": "invitation",
            "animation": animation,
            "background": {
                "effects": [
                    "none",
                    "snow",
                    "hearts",
                    "sparkles",
                    "stars",
                    "fireflies",
                    "balloons",
                    "bubbles",
                    "confetti",
                ],
                "default": {
                    "effect": effect,
                    "density": 2,
                    "speed": 2,
                    "opacity": 50,
                    "palette": palette,
                },
                "max_density": 3,
                "max_speed": 3,
                "max_opacity": 80,
            },
        }
        created = db.execute(
            sa.text("""
            INSERT INTO templates (id, category_id, draft, revision, published_version, latest_version)
            VALUES (:id, 'meeting', :content, 1, 1, 1)
            ON CONFLICT (id) DO NOTHING RETURNING id
        """).bindparams(sa.bindparam("content", type_=JSONB)),
            {"id": slug, "content": content},
        ).scalar_one_or_none()
        if created:
            db.execute(
                sa.text("""
                INSERT INTO template_versions (template_id, version, content, created_at)
                VALUES (:id, 1, :content, :now)
            """).bindparams(sa.bindparam("content", type_=JSONB)),
                {"id": slug, "content": content, "now": datetime.now(UTC)},
            )


def downgrade() -> None:
    raise RuntimeError("Restore a pre-0030 backup; published templates may be referenced")
