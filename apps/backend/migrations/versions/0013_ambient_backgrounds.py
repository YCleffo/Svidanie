import json
from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0013_ambient_backgrounds"
down_revision = "0012_visual_templates"
branch_labels = None
depends_on = None

DEFAULT = {"effect": "none", "density": 2, "speed": 2, "opacity": 50, "palette": "auto"}
POLICIES = {
    "meeting": ["snow", "hearts", "sparkles", "stars", "fireflies"],
    "birthday": ["confetti", "balloons", "hearts", "bubbles"],
    "spring": ["petals", "flowers", "hearts", "sparkles"],
}
EXTRA = [
    "snow",
    "hearts",
    "petals",
    "flowers",
    "confetti",
    "balloons",
    "stars",
    "sparkles",
    "bubbles",
    "autumn",
    "fireflies",
]


def policy(category: str) -> dict[str, Any]:
    choices = POLICIES.get(category, EXTRA)
    first = choices[0]
    return {
        "effects": ["none", *choices],
        "default": {**DEFAULT, "effect": first},
        "max_density": 3,
        "max_speed": 3,
        "max_opacity": 80,
    }


def upgrade() -> None:
    db = op.get_bind()
    categories = db.execute(sa.text("SELECT id FROM template_categories")).scalars().all()
    for category in categories:
        value = json.dumps(policy(str(category)))
        db.execute(
            sa.text("""
            UPDATE templates SET draft = jsonb_set(draft, '{background}', CAST(:value AS jsonb))
            WHERE category_id = :category AND NOT draft ? 'background'
        """),
            {"value": value, "category": category},
        )
        db.execute(
            sa.text("""
            UPDATE template_versions v SET content = jsonb_set(v.content, '{background}', CAST(:value AS jsonb))
            FROM templates t WHERE v.template_id = t.id AND t.category_id = :category
            AND NOT v.content ? 'background'
        """),
            {"value": value, "category": category},
        )
        # Old purchased messages keep their original appearance: background none.
        db.execute(
            sa.text("""
            UPDATE invitations SET snapshot = jsonb_set(snapshot, '{template,background}', CAST(:value AS jsonb))
            WHERE snapshot->>'category_id' = :category AND NOT (snapshot->'template') ? 'background'
        """),
            {"value": value, "category": category},
        )
    db.execute(
        sa.text("""
        UPDATE invitations SET content = jsonb_set(content, '{background}', CAST(:value AS jsonb))
        WHERE NOT content ? 'background'
    """),
        {"value": json.dumps(DEFAULT)},
    )


def downgrade() -> None:
    raise RuntimeError("Restore the pre-0013 backup to preserve configured background data")
