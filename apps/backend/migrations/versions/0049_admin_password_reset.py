"""Track expiring temporary administrator credentials."""

import sqlalchemy as sa
from alembic import op

revision = "0049_admin_password_reset"
down_revision = "0048_metrica_oauth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("password_reset_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(sa.text("SELECT 1 FROM accounts WHERE password_reset_until IS NOT NULL"))
        .first()
    ):
        raise RuntimeError("Resolve pending administrator password resets before downgrade")
    op.drop_column("accounts", "password_reset_until")
