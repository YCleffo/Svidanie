from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_catalog"
down_revision = "0005_media"
branch_labels = None
depends_on = None


def upgrade() -> None:
    categories = op.create_table(
        "template_categories",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.Column("icon", sa.String(12), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
    )
    templates = op.create_table(
        "templates",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "category_id", sa.String(64), sa.ForeignKey("template_categories.id"), nullable=False
        ),
        sa.Column("draft", JSONB(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("published_version", sa.Integer()),
        sa.Column("latest_version", sa.Integer(), nullable=False),
    )
    op.create_index("ix_templates_category_id", "templates", ["category_id"])
    versions = op.create_table(
        "template_versions",
        sa.Column("template_id", sa.String(64), sa.ForeignKey("templates.id"), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("content", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    seeds: list[tuple[str, str, str, str, str, str, list[str]]] = [
        (
            "meeting",
            "Свидание",
            "Приглашение на встречу",
            "heart",
            "Пойдём на свидание?",
            "invitation",
            ["date", "time", "place"],
        ),
        (
            "birthday",
            "День рождения",
            "Личное поздравление",
            "gift",
            "\u0421 днём рождения!",
            "greeting",
            [],
        ),
        ("spring", "8 Марта", "Весеннее поздравление", "flower", "\u0421 8 Марта!", "greeting", []),
    ]
    now = datetime.now(UTC)
    for index, (slug, label, description, icon, title, mode, fields) in enumerate(seeds):
        content = {
            "label": label,
            "title": title,
            "message": "Небольшой сюрприз для особенного человека.",
            "themes": ["rose", "sage", "cream"],
            "default_theme": "rose",
            "mode": mode,
            "fields": fields,
            "animation": "none",
        }
        op.execute(
            categories.insert().values(
                id=slug,
                label=label,
                description=description,
                icon=icon,
                enabled=True,
                sort_order=index,
                revision=1,
            )
        )
        op.execute(
            templates.insert().values(
                id=slug,
                category_id=slug,
                draft=content,
                revision=1,
                published_version=1,
                latest_version=1,
            )
        )
        op.execute(
            versions.insert().values(template_id=slug, version=1, content=content, created_at=now)
        )


def downgrade() -> None:
    for table in ("template_versions", "templates", "template_categories"):
        op.drop_table(table)
