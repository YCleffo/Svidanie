"""Home page FAQ items managed from the administration panel."""

import sqlalchemy as sa
from alembic import op

revision = "0056_home_faq"
down_revision = "0055_payment_order_contact"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "home_faq_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("question", sa.String(200), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("position >= 0", name="ck_home_faq_position"),
    )


def downgrade() -> None:
    op.drop_table("home_faq_items")
