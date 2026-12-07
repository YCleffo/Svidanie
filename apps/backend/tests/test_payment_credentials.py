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
    key = "test_fixture"
    encrypted = encrypt_key("yookassa_test", "12345", key)
    row = MerchantCredential(
        mode="yookassa_test", shop_id="12345", ciphertext=encrypted, revision=1
    )
    assert key not in encrypted and decrypt_key(row) == key
    row.shop_id = "other"
    with pytest.raises(ValueError):
        decrypt_key(row)
    assert prefix_valid("yookassa_test", key)
    assert not prefix_valid("yookassa_live", key)
    payload = CredentialInput(
        shop_id="12345", secret_key=SecretStr(key), password=SecretStr("password"), revision=0
    )
    assert key not in repr(payload) and key not in payload.model_dump_json()


def test_policy_does_not_activate_live_by_saving_keys() -> None:
    config = Settings(deployment_mode="local", payment_mode="disabled")
    assert target_mode(config) is None
    assert allowed_modes(config) == ("yookassa_test", "yookassa_live")
    assert allowed_modes(config.model_copy(update={"deployment_mode": "production"})) == (
        "yookassa_live",
    )
    assert allowed_modes(config.model_copy(update={"telegram_api_test": True})) == ()
