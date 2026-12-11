"""Store executor details, immutable legal snapshots and public launch approval."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0050_commercial_legal"
down_revision = "0049_admin_password_reset"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "platform_branding",
        sa.Column(
            "executor",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("""'{"website":"https://lovrenta.ru"}'::jsonb"""),
        ),
    )
    op.add_column("legal_revisions", sa.Column("published_html", sa.Text()))
    op.add_column("legal_revisions", sa.Column("published_title", sa.Text()))
    op.add_column("legal_revisions", sa.Column("published_notice", sa.Text()))
    op.add_column("legal_revisions", sa.Column("variable_snapshot", postgresql.JSONB()))
    op.add_column("installation_state", sa.Column("public_since", sa.DateTime(timezone=True)))
    op.execute(
        """
        UPDATE installation_state SET public_since = completed_at
        WHERE completed_at IS NOT NULL AND payments_approved_at IS NOT NULL
        """
    )


def downgrade() -> None:
    raise RuntimeError("Downgrading would discard legal snapshots and public launch approval")
