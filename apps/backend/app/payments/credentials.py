"""Encrypted, write-only merchant credentials. Deployment policy stays outside the database."""

import logging
from typing import Literal

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import String, Text, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.router import sessions
from app.config import Settings, settings
from app.core.telegram_test import manual_test_environment
from app.db import Base

MerchantMode = Literal["yookassa_test", "yookassa_live"]
logger = logging.getLogger(__name__)
LOCK_ID = 612050038


class MerchantCredential(Base):
    __tablename__ = "payment_provider_credentials"

    mode: Mapped[str] = mapped_column(String(20), primary_key=True)
    shop_id: Mapped[str] = mapped_column(String(64))
    ciphertext: Mapped[str] = mapped_column(Text)
    revision: Mapped[int]


def vault(config: Settings = settings) -> Fernet:
    return Fernet(config.payment_credentials_key.get_secret_value().encode("ascii"))


def has_vault(config: Settings = settings) -> bool:
    return bool(config.payment_credentials_key.get_secret_value())


def target_mode(config: Settings = settings) -> MerchantMode | None:
    if config.payment_mode == "yookassa_test":
        return "yookassa_test"
    if config.payment_mode == "yookassa_live":
        return "yookassa_live"
    if (
        config.payment_mode == "disabled"
        and not config.telegram_api_test
        and manual_test_environment(config)
    ):
        return "yookassa_test"
    return None


def allowed_modes(config: Settings = settings) -> tuple[MerchantMode, ...]:
    if config.telegram_api_test or config.payment_mode == "mock":
        return ()
    if config.deployment_mode == "production":
        return ("yookassa_live",)
    if manual_test_environment(config):
        return ("yookassa_test",)
    return ("yookassa_test", "yookassa_live")


def encrypt_key(mode: str, shop_id: str, secret: str) -> str:
    return vault().encrypt(f"{mode}:{shop_id}:{secret}".encode()).decode("ascii")


def decrypt_key(row: MerchantCredential) -> str:
    mode, shop_id, secret = vault().decrypt(row.ciphertext.encode("ascii")).decode().split(":", 2)
    if mode != row.mode or shop_id != row.shop_id:
        raise ValueError("Credential binding mismatch")
    return secret


async def lock_configuration(db: AsyncSession, *, exclusive: bool = False) -> None:
    if has_vault():
        # Shared checkout locks and an exclusive write lock serialize shop changes.
        query = (
            "SELECT pg_advisory_xact_lock(:key)"
            if exclusive
            else "SELECT pg_advisory_xact_lock_shared(:key)"
        )
        await db.execute(text(query), {"key": LOCK_ID})


async def runtime_config(db: AsyncSession | None = None) -> Settings:
    selected = target_mode()
    if selected is None or not has_vault():
        return settings
    if db is None:
        async with sessions() as session:
            return await runtime_config(session)
    row = await db.get(MerchantCredential, selected)
    if row is None:
        return settings
    try:
        secret = decrypt_key(row)
    except (InvalidToken, ValueError, UnicodeError):
        logger.warning("Merchant credential vault cannot decrypt configured credentials")
        return settings.model_copy(
            update={"payment_mode": "disabled", "yookassa_shop_id": "", "yookassa_secret_key": ""}
        )
    return settings.model_copy(
        update={
            "payment_mode": selected,
            "yookassa_shop_id": row.shop_id,
            "yookassa_secret_key": secret,
            "payment_test_refunds_enabled": selected == "yookassa_test"
            and (settings.payment_test_refunds_enabled or manual_test_environment(settings)),
        }
    )
