from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Creator(Base):
    __tablename__ = "creators"
    __table_args__ = (
        CheckConstraint(
            "review_login IS NULL OR telegram_id IS NULL",
            name="ck_creators_review_without_telegram",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    display_name: Mapped[str] = mapped_column(String(128))
    username: Mapped[str | None] = mapped_column(String(64))
    telegram_notifications: Mapped[bool] = mapped_column(default=True, server_default=true())
    review_login: Mapped[str | None] = mapped_column(String(64), unique=True)
    review_password_hash: Mapped[str | None] = mapped_column(String(255))
    review_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CreatorSession(Base):
    __tablename__ = "creator_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), index=True
    )
    miniapp: Mapped[bool] = mapped_column(default=False, server_default=false())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LoginChallenge(Base):
    __tablename__ = "telegram_login_challenges"
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    browser_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    creator_id: Mapped[UUID | None] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"))


class InitReplay(Base):
    __tablename__ = "telegram_init_replays"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


Index("ix_creator_sessions_creator_expiry", CreatorSession.creator_id, CreatorSession.expires_at)
