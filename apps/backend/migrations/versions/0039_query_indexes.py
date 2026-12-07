"""Indexes for owner lists, admin periods, payment workers and support history."""

from alembic import op

revision = "0039_query_indexes"
down_revision = "0038_payment_credentials"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_invitations_creator_created_id", "invitations", ("creator_id", "created_at", "id")),
    ("ix_invitations_created_id", "invitations", ("created_at", "id")),
    ("ix_creator_sessions_creator_expiry", "creator_sessions", ("creator_id", "expires_at")),
    ("ix_payment_orders_mode_updated_id", "payment_orders", ("mode", "updated_at", "id")),
    ("ix_payment_orders_mode_created_id", "payment_orders", ("mode", "created_at", "id")),
    (
        "ix_support_tickets_creator_updated_id",
        "support_tickets",
        ("creator_id", "updated_at", "id"),
    ),
    ("ix_support_tickets_updated_id", "support_tickets", ("updated_at", "id")),
    (
        "ix_support_messages_ticket_created_id",
        "support_messages",
        ("ticket_id", "created_at", "id"),
    ),
)


def upgrade() -> None:
    for name, table, columns in INDEXES:
        op.create_index(name, table, list(columns))


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
