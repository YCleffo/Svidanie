"""Store immutable versions of existing legal documents."""

import json
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "0024_legal_documents"
down_revision = "0023_telegram_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "legal_revisions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("slug", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("notice", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_legal_revisions_slug", "legal_revisions", ["slug"])
    documents = json.loads(
        Path(__file__).with_name("0024_legal_seed.json").read_text(encoding="utf-8")
    )
    now = datetime.now(UTC)
    op.bulk_insert(
        table,
        [
            {
                **document,
                "id": uuid4(),
                "effective_on": date(2026, 11, 30),
                "created_at": now,
                "published_at": now,
            }
            for document in documents
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_legal_revisions_slug", table_name="legal_revisions")
    op.drop_table("legal_revisions")
