from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Index, String, text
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
            postgresql_where=text("status IN ('creating','pending','succeeded','review')"),
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    invitation_id: Mapped[UUID] = mapped_column(index=True)
    creator_id: Mapped[UUID] = mapped_column(index=True)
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
