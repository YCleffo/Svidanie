"""Executor identity, with shared contacts owned by the branding singleton."""

import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.branding.contracts import PublicBranding
from app.branding.models import Branding

LegalType = Literal["ip", "company", "self_employed"]
TYPE_LABELS: dict[LegalType, str] = {
    "ip": "Индивидуальный предприниматель",
    "company": "Юридическое лицо",
    "self_employed": "Самозанятый",
}
BASE_REQUIRED = ("legal_type", "legal_name", "inn", "legal_address", "email", "phone", "website")
CONTACT_FIELDS = {"email", "support_telegram"}
router = APIRouter(prefix="/api/admin/executor", tags=["legal"])
Actor = Annotated[AccountView, Depends(current_account)]


class Executor(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    legal_name: str | None = Field(default=None, max_length=250)
    legal_short_name: str | None = Field(default=None, max_length=150)
    legal_type: LegalType | None = None
    inn: str | None = Field(default=None, max_length=12)
    ogrn: str | None = Field(default=None, max_length=15)
    kpp: str | None = Field(default=None, max_length=9)
    legal_address: str | None = Field(default=None, max_length=600)
    postal_address: str | None = Field(default=None, max_length=600)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=32)
    support: str | None = Field(default=None, max_length=250)
    support_telegram: str | None = Field(default=None, max_length=33)
    website: str | None = Field(default=None, max_length=500)
    tax_regime: str | None = Field(default=None, max_length=120)

    @field_validator("*", mode="before")
    @classmethod
    def blank_to_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("*")
    @classmethod
    def clean_text(cls, value: object) -> object:
        if isinstance(value, str) and any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Недопустимый управляющий символ.")
        return value

    @field_validator("email")
    @classmethod
    def email_format(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(
            r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@"
            r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
            r"[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
            value,
        ):
            raise ValueError("Укажите email, например name@example.ru.")
        if value is not None and len(value.rpartition("@")[0]) > 64:
            raise ValueError("Часть адреса до @ не должна быть длиннее 64 символов.")
        return value

    @field_validator("support_telegram")
    @classmethod
    def telegram_format(cls, value: str | None) -> str | None:
        try:
            return PublicBranding.validate_telegram(value)
        except ValueError:
            raise ValueError(
                "Укажите имя пользователя Telegram, например @lovrenta_support."
            ) from None

    @field_validator("phone")
    @classmethod
    def phone_format(cls, value: str | None) -> str | None:
        if value is not None and (
            not re.fullmatch(
                r"\+?(?:[0-9]+|[0-9]* ?\([0-9]{2,6}\)(?: ?[0-9]+)?)(?:[ -][0-9]+)*",
                value,
            )
            or not 10 <= sum(char.isdecimal() for char in value) <= 15
        ):
            raise ValueError("Укажите телефон и код страны или города (от 10 до 15 цифр).")
        return value

    @field_validator("website")
    @classmethod
    def website_format(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            parts = urlsplit(value)
            _ = parts.port
            if (
                parts.scheme == "https"
                and parts.hostname
                and "." in parts.hostname
                and re.fullmatch(r"[a-z0-9.-]+", parts.hostname.encode("idna").decode("ascii"))
                and all(
                    part and not part.startswith("-") and not part.endswith("-")
                    for part in parts.hostname.split(".")
                )
                and parts.username is None
                and parts.password is None
                and not parts.fragment
                and not any(char.isspace() or char == "\\" for char in value)
            ):
                return value
        except (ValueError, UnicodeError):
            pass
        raise ValueError("Укажите корректный HTTPS-адрес, например https://lovrenta.ru.")


class ExecutorUpdate(Executor):
    revision: int = Field(ge=1)


class ExecutorView(Executor):
    revision: int
    required_fields: list[str]
    missing_fields: list[str]
    ready: bool
    legal_types: dict[LegalType, str]
    required_by_type: dict[LegalType, list[str]]


def check_digit(value: str, weights: tuple[int, ...]) -> int:
    return (
        sum(
            int(digit) * weight
            for digit, weight in zip(value[: len(weights)], weights, strict=True)
        )
        % 11
        % 10
    )


def valid_inn(value: str) -> bool:
    if not re.fullmatch(r"[0-9]{10}|[0-9]{12}", value) or not int(value):
        return False
    if len(value) == 10:
        return check_digit(value, (2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(value[-1])
    return check_digit(value, (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(value[-2]) and check_digit(
        value, (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
    ) == int(value[-1])


def required_fields(kind: LegalType | None) -> list[str]:
    return [
        *BASE_REQUIRED,
        *(("ogrn", "kpp") if kind == "company" else ("ogrn",) if kind == "ip" else ()),
    ]


def registration_errors(values: Executor) -> dict[str, str]:
    kind = values.legal_type
    errors: dict[str, str] = {}
    if values.inn and (
        not valid_inn(values.inn) or (kind and len(values.inn) != (10 if kind == "company" else 12))
    ):
        errors["inn"] = "Проверьте длину и контрольные цифры ИНН для выбранной формы."
    if number := values.ogrn:
        valid = bool(re.fullmatch(r"[15][0-9]{12}|3[0-9]{14}", number))
        if valid:
            valid = int(number[:-1]) % (11 if len(number) == 13 else 13) % 10 == int(number[-1])
        if (
            not valid
            or (kind == "company" and len(number) != 13)
            or (kind == "ip" and len(number) != 15)
            or kind == "self_employed"
        ):
            errors["ogrn"] = (
                "Без статуса ИП оставьте поле пустым."
                if kind == "self_employed"
                else "Проверьте формат и контрольную цифру ОГРН или ОГРНИП."
            )
    if values.kpp and (
        kind in ("ip", "self_employed")
        or not re.fullmatch(r"[0-9]{4}[0-9A-Z]{2}[0-9]{3}", values.kpp)
    ):
        errors["kpp"] = (
            "КПП указывают только юридические лица."
            if kind in ("ip", "self_employed")
            else "Проверьте формат КПП (9 символов)."
        )
    return errors


def executor_view(row: Branding) -> ExecutorView:
    # Older branding contacts may have passed a less strict validator. Preserve the
    # original contact and report it as incomplete until the owner corrects it.
    values = Executor.model_validate(row.executor)
    original_contacts = {"email": row.contact_email, "support_telegram": row.support_telegram}
    invalid = set(registration_errors(values))
    for key, value in original_contacts.items():
        try:
            contact = Executor.model_validate({key: value})
            values = values.model_copy(update={key: getattr(contact, key)})
        except ValidationError:
            invalid.add(key)
    required = required_fields(values.legal_type)
    missing = [field for field in required if not getattr(values, field)]
    result = ExecutorView(
        **values.model_dump(),
        revision=row.revision,
        required_fields=required,
        missing_fields=missing + sorted(invalid.difference(missing)),
        ready=not missing and not invalid,
        legal_types=TYPE_LABELS,
        required_by_type={kind: required_fields(kind) for kind in TYPE_LABELS},
    )
    return result.model_copy(
        update={key: value for key, value in original_contacts.items() if key in invalid}
    )


async def branding_row(db: AsyncSession, *, lock: bool = False) -> Branding:
    row = await db.get(Branding, 1, with_for_update={"read": True} if lock else None)
    if row is None:
        raise HTTPException(503, "Branding not initialized")
    return row


@router.get("")
async def read_executor(_: Actor, response: Response) -> ExecutorView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        return executor_view(await branding_row(db))


@router.put("", dependencies=[Depends(same_origin)])
async def update_executor(
    payload: ExecutorUpdate, actor: Actor, response: Response
) -> ExecutorView:
    response.headers["Cache-Control"] = "no-store"
    if errors := registration_errors(payload):
        raise HTTPException(
            422, [{"loc": ["body", field], "msg": message} for field, message in errors.items()]
        )
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.get(Branding, 1, with_for_update=True)
        if row is None:
            raise HTTPException(503, "Branding not initialized")
        if row.revision != payload.revision:
            raise HTTPException(409, "Settings have changed; reload before saving")
        old = executor_view(row)
        new = payload.model_dump(exclude={"revision"})
        changed = [key for key, value in new.items() if value != getattr(old, key)]
        if changed:
            row.executor = payload.model_dump(exclude={"revision", *CONTACT_FIELDS})
            row.contact_email, row.support_telegram = payload.email, payload.support_telegram
            row.revision += 1
            row.updated_at, row.updated_by = datetime.now(UTC), actor.id
            record(db, actor, "executor.updated", "platform_branding", ",".join(changed))
        return executor_view(row)
