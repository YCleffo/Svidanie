"""Durable test-provider refund intent and retry state."""

import sqlalchemy as sa
from alembic import op

revision = "0017_refund_operations"
down_revision = "0016_finance_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "refund_operations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "order_id", sa.Uuid(), sa.ForeignKey("payment_orders.id"), nullable=False, unique=True
        ),
        sa.Column("provider_id", sa.Uuid(), nullable=True, unique=True),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('creating','pending','succeeded','canceled','review')",
            name="ck_refund_operation_status",
        ),
    )


def downgrade() -> None:
    raise RuntimeError("Restore verified backup; refund intent history must be preserved")
