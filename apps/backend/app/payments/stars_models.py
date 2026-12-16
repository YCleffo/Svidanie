"""Telegram Stars tariff and payment metadata; amounts are integer XTR, never RUB."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class StarsTariff(Base):
    __tablename__ = "stars_tariffs"
    __table_args__ = (
        CheckConstraint("amount_xtr BETWEEN 1 AND 10000", name="ck_stars_amount"),
        CheckConstraint(
            "old_amount_xtr IS NULL OR (old_amount_xtr > amount_xtr AND old_amount_xtr <= 10000)",
            name="ck_stars_old_amount",
        ),
        CheckConstraint(
            "product IN ('publication','edit','extend30','extend90','extend365','premium')",
            name="ck_stars_product",
        ),
        CheckConstraint("revision >= 1", name="ck_stars_revision"),
    )
    product: Mapped[str] = mapped_column(String(20), primary_key=True)
    label: Mapped[str] = mapped_column(String(100))
    amount_xtr: Mapped[int]
    old_amount_xtr: Mapped[int | None]
    enabled: Mapped[bool]
    revision: Mapped[int]


class StarsPayment(Base):
    __tablename__ = "stars_payments"
    order_id: Mapped[UUID] = mapped_column(ForeignKey("payment_orders.id"), primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger)
    invoice_payload: Mapped[str] = mapped_column(String(64), unique=True)
    precheckout_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    charge_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
