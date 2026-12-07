from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


class AdminLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    login: str = Field(min_length=1, max_length=100)

    @field_validator("login")
    @classmethod
    def normalize_login(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not 1 <= len(normalized) <= 100 or any(
            char.isspace() or ord(char) < 32 for char in normalized
        ):
            raise ValueError("Invalid login")
        return normalized


class AdminCreate(AdminLogin):
    password: str = Field(min_length=12, max_length=128)


class ManagementPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=128)


class AdminEdit(AdminLogin, ManagementPassword):
    pass


class PasswordResetResult(BaseModel):
    delivery: str
    temporary_password: str | None = None
    expires_at: datetime


class AdminStatus(ManagementPassword):
    model_config = ConfigDict(extra="forbid")
    active: bool


class AdminView(BaseModel):
    id: UUID
    login: str
    active: bool
    locked_until: datetime | None
    telegram_linked: bool = False
    must_change_password: bool = False


class AdminPage(BaseModel):
    items: list[AdminView]
    total: int


class AuditView(BaseModel):
    id: UUID
    actor_login: str
    action: str
    target: str
    detail: str
    created_at: datetime


class AuditPage(BaseModel):
    items: list[AuditView]
    total: int


class Overview(BaseModel):
    accounts: int
    active_accounts: int
    active_sessions: int
    audit_events: int
    branding_revision: int
