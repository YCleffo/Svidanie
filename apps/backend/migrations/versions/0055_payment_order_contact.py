"""Store payer email or phone on payment orders for fiscal receipts."""

import sqlalchemy as sa
from alembic import op

revision = "0055_payment_order_contact"
down_revision = "0054_legal_custom_variables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payment_orders", sa.Column("customer_contact", sa.Text()))


def downgrade() -> None:
    raise RuntimeError("Downgrading would discard payer contacts stored on orders")
