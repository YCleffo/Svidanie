"""Offer balloons in new meeting template versions without rewriting snapshots."""

from datetime import UTC, datetime
from typing import cast

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0029_meeting_balloons"
down_revision = "0028_stars_receipts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind()
    rows = (
        db.execute(
            sa.text("""
        SELECT t.id, t.latest_version, t.draft, v.content
        FROM templates t
        LEFT JOIN template_versions v ON v.template_id = t.id
            AND v.version = t.published_version
        WHERE t.category_id = 'meeting'
        FOR UPDATE OF t
    """)
        )
        .mappings()
        .all()
    )
    for row in rows:
        draft = add_balloon(row["draft"])
        published = add_balloon(row["content"])
        if draft is None and published is None:
            continue
        if draft is not None:
            db.execute(
                sa.text("""
                UPDATE templates SET draft = :draft WHERE id = :id
            """).bindparams(sa.bindparam("draft", type_=JSONB)),
                {"draft": draft, "id": row["id"]},
            )
        if published is not None:
            version = row["latest_version"] + 1
            db.execute(
                sa.text("""
                INSERT INTO template_versions (template_id, version, content, created_at)
                VALUES (:id, :version, :content, :now)
            """).bindparams(sa.bindparam("content", type_=JSONB)),
                {
                    "id": row["id"],
                    "version": version,
                    "content": published,
                    "now": datetime.now(UTC),
                },
            )
            db.execute(
                sa.text("""
                UPDATE templates SET published_version = :version, latest_version = :version
                WHERE id = :id
            """),
                {"id": row["id"], "version": version},
            )
        db.execute(
            sa.text("UPDATE templates SET revision = revision + 1 WHERE id = :id"),
            {"id": row["id"]},
        )


def add_balloon(content: object) -> dict[str, object] | None:
    if not isinstance(content, dict):
        return None
    card = cast(dict[str, object], content)
    policy = card.get("background")
    if not isinstance(policy, dict):
        return None
    background = cast(dict[str, object], policy)
    effects = background.get("effects")
    if not isinstance(effects, list):
        return None
    supported = cast(list[object], effects)
    if "balloons" in supported:
        return None
    return {**card, "background": {**background, "effects": [*supported, "balloons"]}}


def downgrade() -> None:
    raise RuntimeError("Restore a pre-0029 backup; new template versions may be referenced")
