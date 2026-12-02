"""Add encrypted Yandex Metrica integration and pending OAuth state."""

import sqlalchemy as sa
from alembic import op

revision = "0025_metrica_integration"
down_revision = "0024_legal_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "metrica_integration",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("access", sa.Text()),
        sa.Column("refresh", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("counter_id", sa.String(32)),
        sa.Column("pending_session", sa.String(64)),
        sa.Column("pending_verifier", sa.Text()),
        sa.Column("pending_until", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(table, [{"id": 1}])


def downgrade() -> None:
    op.drop_table("metrica_integration")
