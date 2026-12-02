"""Durable Stars receipts and retry state."""

import sqlalchemy as sa
from alembic import op

revision = "0028_stars_receipts"
down_revision = "0027_stars_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stars_receipts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("charge_id", sa.String(255), nullable=False),
        sa.Column("payload", sa.String(128), nullable=False),
        sa.Column("user_id", sa.BigInteger()),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("reason", sa.String(40)),
        sa.UniqueConstraint("kind", "charge_id", name="uq_stars_receipt"),
        sa.CheckConstraint("kind IN ('payment','refund')", name="ck_stars_receipt_kind"),
        sa.CheckConstraint("amount > 0 AND attempts >= 0", name="ck_stars_receipt_amount"),
        sa.CheckConstraint(
            "status IN ('pending','processed','review')", name="ck_stars_receipt_status"
        ),
    )
    op.create_index("ix_stars_receipts_available_at", "stars_receipts", ["available_at"])


def downgrade() -> None:
    op.drop_table("stars_receipts")
