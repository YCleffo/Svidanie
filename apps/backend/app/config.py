from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        secrets_dir="/run/secrets" if Path("/run/secrets").is_dir() else None
    )
    metrica_client_id: str = ""
    metrica_client_secret: SecretStr = SecretStr("")
    metrica_encryption_key: SecretStr = SecretStr("")
    deployment_mode: str = "local"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "svidanie"
    postgres_user: str = "svidanie"
    postgres_password: str = ""
    media_root: str = "/var/lib/platform-media"
    bot_enabled: bool = False
    telegram_auth_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    telegram_proxy_url: SecretStr = SecretStr("")
    telegram_stars_enabled: bool = False
    telegram_stars_refunds_enabled: bool = False
    payment_credentials_key: SecretStr = SecretStr("")
    payment_mode: str = "disabled"
    payment_test_guard: str = ""
    payment_test_refunds_enabled: bool = False
    payment_return_origin: str = ""
    yookassa_shop_id: str = ""
    yookassa_secret_key: str = ""
    payment_live_approved: bool = False
    gift_certificates_live_enabled: bool = False
    payment_fiscal_external_confirmed: bool = False
    payment_receipt_vat_code: int = 6
    auth_cookie_secure: bool = True
    auth_origins: str = "http://localhost:8077,http://127.0.0.1:8077"

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


settings = Settings()
