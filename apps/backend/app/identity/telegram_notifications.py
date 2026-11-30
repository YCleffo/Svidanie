from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TelegramNotification(Base):
    __tablename__ = "telegram_notifications"
    __table_args__ = (UniqueConstraint("creator_id", "event_key", name="uq_telegram_event"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), index=True
    )
    event_key: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(32))
    invitation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("invitations.id", ondelete="CASCADE")
    )
    expected_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str | None] = mapped_column(String(20))


async def enqueue(
    db: AsyncSession,
    creator_id: UUID,
    event_key: str,
    kind: str,
    *,
    invitation_id: UUID | None = None,
    expiry: datetime | None = None,
    available_at: datetime | None = None,
) -> None:
    now = datetime.now(UTC)
    await db.execute(
        insert(TelegramNotification)
        .values(
            id=uuid4(),
            creator_id=creator_id,
            event_key=event_key,
            kind=kind,
            invitation_id=invitation_id,
            expected_expiry=expiry,
            created_at=now,
            available_at=available_at or now,
            attempts=0,
        )
        .on_conflict_do_nothing(constraint="uq_telegram_event")
    )


async def schedule_expiry(
    db: AsyncSession, creator_id: UUID, invitation_id: UUID, expiry: datetime
) -> None:
    key = f"{invitation_id}:{expiry.isoformat()}"
    await enqueue(
        db,
        creator_id,
        "expiring:" + key,
        "expiring",
        invitation_id=invitation_id,
        expiry=expiry,
        available_at=expiry - timedelta(days=1),
    )
    await enqueue(
        db,
        creator_id,
        "expired:" + key,
        "expired",
        invitation_id=invitation_id,
        expiry=expiry,
        available_at=expiry,
    )
