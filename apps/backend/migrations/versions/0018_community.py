"""Verified customer reviews and moderated partner referral accounts."""

import sqlalchemy as sa
from alembic import op

revision = "0018_community"
down_revision = "0017_refund_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "creator_id",
            sa.Uuid(),
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("alias", sa.String(40), nullable=False),
        sa.Column("body", sa.String(600), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
        sa.CheckConstraint("status IN ('pending','approved','rejected')", name="ck_review_status"),
    )
    op.create_table(
        "partners",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "creator_id",
            sa.Uuid(),
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("code", sa.String(24), nullable=False, unique=True),
        sa.Column("description", sa.String(400), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending','approved','rejected')", name="ck_partner_status"),
    )
    op.create_table(
        "partner_referrals",
        sa.Column(
            "creator_id",
            sa.Uuid(),
            sa.ForeignKey("creators.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "partner_id",
            sa.Uuid(),
            sa.ForeignKey("partners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_partner_referrals_partner_id", "partner_referrals", ["partner_id"])


def downgrade() -> None:
    raise RuntimeError("Use a verified pre-deployment backup; preserve community data")
