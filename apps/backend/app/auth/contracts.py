from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, PrivateAttr


class LoginRequest(BaseModel):
    login: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class PasswordChange(BaseModel):
    model_config = {"extra": "forbid"}
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class AccountView(BaseModel):
    id: UUID
    login: str
    role: Literal["admin"]
    must_change_password: bool = False
    _session_hash: str | None = PrivateAttr(default=None)

    @property
    def session_hash(self) -> str | None:
        return self._session_hash

    def bind_session(self, digest: str) -> None:
        self._session_hash = digest
