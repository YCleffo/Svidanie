"""Persist administrator-managed Metrica OAuth application credentials."""

import sqlalchemy as sa
from alembic import op

revision = "0048_metrica_oauth"
down_revision = "0047_installation_state"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("metrica_integration", sa.Column("oauth_client_id", sa.String(128)))
    op.add_column("metrica_integration", sa.Column("oauth_client_secret", sa.Text()))


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(sa.text("SELECT 1 FROM metrica_integration WHERE oauth_client_secret IS NOT NULL"))
        .first()
        is not None
    ):
        raise RuntimeError("Cannot discard configured Metrica OAuth credentials")
    op.drop_column("metrica_integration", "oauth_client_secret")
    op.drop_column("metrica_integration", "oauth_client_id")
