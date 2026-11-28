import sqlalchemy as sa
from alembic import op

revision = "0009_invitation_access"
down_revision = "0008_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("invitations", sa.Column("opens_at", sa.DateTime(timezone=True)))
    op.add_column("invitations", sa.Column("pin_hash", sa.String(160)))
    op.add_column(
        "invitations",
        sa.Column("pin_failed_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.alter_column("invitations", "pin_failed_attempts", server_default=None)
    op.add_column("invitations", sa.Column("pin_locked_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    for column in ("pin_locked_until", "pin_failed_attempts", "pin_hash", "opens_at"):
        op.drop_column("invitations", column)
