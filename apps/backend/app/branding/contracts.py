import re
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PublicBranding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, max_length=100)
    logoUrl: str | None = Field(default=None, max_length=500)
    faviconUrl: str | None = Field(default=None, max_length=500)
    primaryColor: str = "#a43b54"
    description: str = Field(
        default="Интерактивные открытки и приглашения", min_length=1, max_length=300
    )
    seoTitle: str | None = Field(default=None, max_length=120)
    contactEmail: str | None = Field(default=None, max_length=254)
    supportTelegram: str | None = Field(default=None, max_length=33)
    mediaEnabled: bool = True

    @field_validator("name", "seoTitle", "contactEmail", "logoUrl", "faviconUrl", mode="before")
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("logoUrl", "faviconUrl")
    @classmethod
    def validate_asset(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(char.isspace() or ord(char) < 32 for char in value) or "\\" in value:
            raise ValueError("Invalid asset URL")
        if value in {"/brand/lovrenta.svg", "/brand/loventra.svg"}:
            return "/brand/lovrenta.svg"
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Use an HTTPS asset URL or the bundled Lovrenta logo")
        return value

    @field_validator("supportTelegram")
    @classmethod
    def validate_telegram(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        username = value.removeprefix("@")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}", username):
            raise ValueError("Expected a Telegram username, not a URL")
        return username

    @field_validator("primaryColor")
    @classmethod
    def validate_color(cls, value: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError("Expected #RRGGBB")
        return value.lower()

    @field_validator("contactEmail")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", value):
            raise ValueError("Invalid email")
        return value


class BrandingUpdate(PublicBranding):
    revision: int = Field(ge=1)


class BrandingView(PublicBranding):
    revision: int
