import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from app.config import Settings, settings
from app.payments.credentials import (
    MerchantCredential,
    allowed_modes,
    decrypt_key,
    encrypt_key,
    target_mode,
)
from app.payments.credentials_router import CredentialInput, prefix_valid


def test_encrypted_merchant_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        settings, "payment_credentials_key", SecretStr(Fernet.generate_key().decode("ascii"))
    )
    key = "live_fixture"
    encrypted = encrypt_key("yookassa_live", "12345", key)
    row = MerchantCredential(
        mode="yookassa_live", shop_id="12345", ciphertext=encrypted, revision=1
    )
    assert key not in encrypted and decrypt_key(row) == key
    row.shop_id = "other"
    with pytest.raises(ValueError):
        decrypt_key(row)
    assert prefix_valid("yookassa_live", key)
    assert not prefix_valid("yookassa_live", "test_fixture")
    payload = CredentialInput(
        shop_id="12345", secret_key=SecretStr(key), password=SecretStr("password"), revision=0
    )
    assert key not in repr(payload) and key not in payload.model_dump_json()


def test_policy_does_not_activate_live_by_saving_keys() -> None:
    config = Settings(deployment_mode="local", payment_mode="disabled")
    assert target_mode(config) is None
    assert allowed_modes() == ("yookassa_live",)
    assert target_mode(config.model_copy(update={"payment_mode": "mock"})) is None
    assert target_mode(config.model_copy(update={"payment_mode": "yookassa_test"})) is None


@pytest.mark.anyio
async def test_mock_disabled_on_installed_database(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime

    from app.core.installation import InstallationState
    from app.payments.credentials import runtime_config

    monkeypatch.setattr(settings, "deployment_mode", "local")
    monkeypatch.setattr(settings, "payment_mode", "mock")

    async def installed(*_args: object) -> InstallationState:
        return InstallationState(id=1, completed_at=datetime.now(UTC))

    monkeypatch.setattr("app.payments.credentials.read_installation", installed)
    assert (await runtime_config()).payment_mode == "disabled"

    async def open_preview(*_args: object) -> InstallationState:
        return InstallationState(id=1, public_since=datetime.now(UTC))

    monkeypatch.setattr("app.payments.credentials.read_installation", open_preview)
    assert (await runtime_config()).payment_mode == "disabled"

    async def fresh(*_args: object) -> InstallationState:
        return InstallationState(id=1)

    monkeypatch.setattr("app.payments.credentials.read_installation", fresh)
    assert (await runtime_config()).payment_mode == "mock"
