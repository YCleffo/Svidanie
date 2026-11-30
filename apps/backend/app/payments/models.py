from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Tariff(Base):
    __tablename__ = "payment_tariffs"
    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(100))
    amount_minor: Mapped[int]
    enabled: Mapped[bool]
    revision: Mapped[int]


class PaymentOrder(Base):
    __tablename__ = "payment_orders"
    __table_args__ = (
        Index(
            "uq_payment_active_invitation",
            "invitation_id",
            unique=True,
            postgresql_where=text(
                "product = 'publication' AND status IN ('creating','pending','succeeded','review')"
            ),
        ),
        Index(
            "uq_payment_pending_addon",
            "invitation_id",
            unique=True,
            postgresql_where=text(
                "product <> 'publication' AND status IN ('creating','pending','review')"
            ),
        ),
        CheckConstraint(
            "product IN ('publication','edit','extend30','extend90','extend365')",
            name="ck_payment_product",
        ),
        CheckConstraint(
            "credits_used >= 0 AND credits_used <= edit_credits AND ((product='publication' AND extension_days=0 AND edit_credits=0) OR (product='edit' AND extension_days=0 AND edit_credits=1) OR (product='extend30' AND extension_days=30 AND edit_credits=1) OR (product='extend90' AND extension_days=90 AND edit_credits=2) OR (product='extend365' AND extension_days=365 AND edit_credits=4))",
            name="ck_payment_credits",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    invitation_id: Mapped[UUID] = mapped_column(index=True)
    creator_id: Mapped[UUID] = mapped_column(index=True)
    product: Mapped[str] = mapped_column(
        String(20), default="publication", server_default="publication"
    )
    extension_days: Mapped[int] = mapped_column(default=0, server_default="0")
    edit_credits: Mapped[int] = mapped_column(default=0, server_default="0")
    credits_used: Mapped[int] = mapped_column(default=0, server_default="0")
    benefits_revoked: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    invitation_revision: Mapped[int]
    amount_minor: Mapped[int]
    label: Mapped[str] = mapped_column(String(100))
    mode: Mapped[str] = mapped_column(String(20))
    shop_id: Mapped[str] = mapped_column(String(64))
    return_url: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(12), index=True)
    provider_id: Mapped[UUID | None] = mapped_column(unique=True)
    confirmation_url: Mapped[str | None] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FinanceEvent(Base):
    __tablename__ = "finance_events"
    __table_args__ = (
        CheckConstraint("kind IN ('capture','refund')", name="ck_finance_kind"),
        CheckConstraint(
            "amount_minor > 0 AND cumulative_minor >= amount_minor", name="ck_finance_amount"
        ),
        UniqueConstraint("order_id", "kind", "cumulative_minor", name="uq_finance_event"),
        Index(
            "uq_finance_capture", "order_id", unique=True, postgresql_where=text("kind = 'capture'")
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("payment_orders.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    mode: Mapped[str] = mapped_column(String(20))
    amount_minor: Mapped[int]
    cumulative_minor: Mapped[int]
    source: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class RefundOperation(Base):
    __tablename__ = "refund_operations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('creating','pending','succeeded','canceled','review')",
            name="ck_refund_operation_status",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("payment_orders.id"), unique=True)
    provider_id: Mapped[UUID | None] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
