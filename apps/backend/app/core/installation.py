"""Persistent production installation and request-scoped Telegram configuration."""

import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import BigInteger, CheckConstraint, DateTime, String, Text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.router import sessions
from app.config import Settings, settings
from app.db import Base

logger = logging.getLogger(__name__)


class InstallationState(Base):
    __tablename__ = "installation_state"
    __table_args__ = (CheckConstraint("id = 1", name="ck_installation_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payments_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    public_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    telegram_ciphertext: Mapped[str | None] = mapped_column(Text)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger)
    telegram_username: Mapped[str | None] = mapped_column(String(32))
    telegram_revision: Mapped[int]
    bot_ready_revision: Mapped[int]
    bot_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


telegram_context: ContextVar[Settings | None] = ContextVar("telegram_context", default=None)


def telegram_settings() -> Settings:
    return telegram_context.get() or settings


def installation_required(row: InstallationState | None, config: Settings = settings) -> bool:
    return config.deployment_mode == "production" and (
        row is None or row.completed_at is None or row.payments_approved_at is None
    )


def public_setup_required(row: InstallationState | None, config: Settings = settings) -> bool:
    return config.deployment_mode == "production" and (row is None or row.public_since is None)


def token_vault(config: Settings) -> Fernet:
    return Fernet(config.payment_credentials_key.get_secret_value().encode("ascii"))


def encrypt_token(config: Settings, bot_id: int, username: str, token: str) -> str:
    return (
        token_vault(config)
        .encrypt(f"telegram:{bot_id}:{username}:{token}".encode("ascii"))
        .decode("ascii")
    )


def telegram_config(row: InstallationState | None, config: Settings = settings) -> Settings:
    if config.deployment_mode != "production":
        return config
    disabled = config.model_copy(
        update={
            "bot_enabled": False,
            "telegram_auth_enabled": False,
            "telegram_bot_token": "",
            "telegram_bot_username": "",
            "telegram_stars_enabled": False,
            "telegram_stars_refunds_enabled": False,
        }
    )
    if (
        row is None
        or not row.telegram_ciphertext
        or not row.telegram_id
        or not row.telegram_username
    ):
        return disabled
    try:
        prefix, bot_id, username, token = (
            token_vault(config)
            .decrypt(row.telegram_ciphertext.encode("ascii"))
            .decode("ascii")
            .split(":", 3)
        )
        if (
            prefix != "telegram"
            or bot_id != str(row.telegram_id)
            or username != row.telegram_username
            or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username)
            or not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token)
            or token.split(":", 1)[0] != bot_id
        ):
            raise ValueError("Invalid Telegram credential binding")
    except (InvalidToken, ValueError, UnicodeError):
        logger.warning("Installation Telegram credential cannot be decrypted")
        return disabled
    return config.model_copy(
        update={
            "bot_enabled": True,
            "telegram_auth_enabled": True,
            "telegram_bot_token": token,
            "telegram_bot_username": username,
            "telegram_stars_enabled": config.telegram_stars_enabled
            and not installation_required(row, config),
            "telegram_stars_refunds_enabled": config.telegram_stars_refunds_enabled
            and not installation_required(row, config),
        }
    )


async def read_installation(db: AsyncSession | None = None) -> InstallationState | None:
    if db is not None:
        return await db.get(InstallationState, 1)
    async with sessions() as session:
        return await read_installation(session)


def polling_ready(row: InstallationState | None) -> bool:
    if row is None or row.telegram_revision <= 0 or row.bot_seen_at is None:
        return False
    return row.bot_ready_revision == row.telegram_revision and (
        datetime.now(UTC) - timedelta(seconds=120) <= row.bot_seen_at <= datetime.now(UTC)
    )


async def mark_polling_ready(revision: int) -> None:
    if revision <= 0:
        return
    async with sessions() as db, db.begin():
        await db.execute(
            update(InstallationState)
            .where(
                InstallationState.id == 1,
                InstallationState.telegram_revision == revision,
            )
            .values(bot_ready_revision=revision, bot_seen_at=datetime.now(UTC))
        )
