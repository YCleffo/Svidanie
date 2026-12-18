"""Versioned legal documents and administrative publishing."""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Date, DateTime, String, Text, Uuid, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.branding.executor import TYPE_LABELS, branding_row, executor_view
from app.db import Base
from app.payments.addons import PRODUCTS
from app.payments.models import Tariff

Slug = Literal["offer", "privacy", "cookies", "consent"]
Actor = Annotated[AccountView, Depends(current_account)]
router = APIRouter(prefix="/api", tags=["legal"])


class LegalRevision(Base):
    __tablename__ = "legal_revisions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(200))
    notice: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    effective_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_html: Mapped[str | None] = mapped_column(Text)
    published_title: Mapped[str | None] = mapped_column(Text)
    published_notice: Mapped[str | None] = mapped_column(Text)
    variable_snapshot: Mapped[dict[str, str | None] | None] = mapped_column(
        JSONB(none_as_null=True)
    )


class LegalCustomVariable(Base):
    __tablename__ = "legal_custom_variables"

    token: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


TAGS = frozenset(
    {
        "p",
        "div",
        "br",
        "h2",
        "h3",
        "h4",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "s",
        "ul",
        "ol",
        "li",
        "blockquote",
        "a",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "hr",
    }
)
VOID = frozenset({"br", "hr"})
TEXT_BOUNDARIES = TAGS - {"a", "strong", "b", "em", "i", "u", "s"}
DROP_CONTENT = frozenset(
    {"script", "style", "iframe", "object", "embed", "svg", "math", "template"}
)


def safe_href(value: str) -> bool:
    if not value or any(ord(char) < 33 or char == "\\" for char in value):
        return False
    if value.startswith("/") and not value.startswith("//"):
        return True
    if value.startswith("#"):
        return True
    try:
        parts = urlsplit(value)
        _ = parts.port
        return bool(
            (
                parts.scheme in {"http", "https"}
                and parts.hostname
                and parts.username is None
                and parts.password is None
            )
            or (parts.scheme == "mailto" and parts.path and not parts.netloc)
        )
    except ValueError:
        return False


class LegalHTML(HTMLParser):
    def __init__(
        self,
        values: Mapping[str, str | None] | None = None,
        registry: "Mapping[str, Variable] | None" = None,
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.output: list[str] = []
        self.stack: list[str] = []
        self.skipped: list[str] = []
        self.values = values
        self.registry = REGISTRY if registry is None else registry
        self.tokens: Counter[str] = Counter()
        self.text_parts: list[str] = []
        self.link_tokens: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skipped:
            if tag in DROP_CONTENT:
                self.skipped.append(tag)
            return
        if tag in DROP_CONTENT:
            self.skipped.append(tag)
            return
        if tag not in TAGS:
            return
        if tag in TEXT_BOUNDARIES:
            self.text_parts.append("\n")
        attributes = ""
        if tag == "a":
            href = next((value for key, value in attrs if key == "href" and value), None)
            if href:
                self.link_tokens.update(token_ids(href))
            if href and safe_href(href):
                attributes = f' href="{escape(href, quote=True)}" rel="noopener noreferrer"'
        if tag in {"h2", "h3", "h4"}:
            anchor = next((value for key, value in attrs if key == "id" and value), None)
            if anchor and re.fullmatch(r"legal-[a-z][a-z0-9-]{0,40}", anchor):
                attributes = f' id="{anchor}"'
        if tag in {"th", "td"}:
            for key, value in attrs:
                if key in {"colspan", "rowspan"} and value and re.fullmatch(r"[1-9][0-9]?", value):
                    attributes += f' {key}="{value}"'
        self.output.append(f"<{tag}{attributes}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if self.skipped:
            if tag == self.skipped[-1]:
                self.skipped.pop()
            return
        if tag in self.stack:
            if tag in TEXT_BOUNDARIES:
                self.text_parts.append("\n")
            while self.stack:
                closing = self.stack.pop()
                self.output.append(f"</{closing}>")
                if closing == tag:
                    break

    def handle_data(self, data: str) -> None:
        if not self.skipped:
            self.tokens.update(token_keys(data))
            self.text_parts.append(data)
            self.output.append(
                escape(replace_tokens(data, self.values, self.registry), quote=False)
            )

    def result(self) -> str:
        self.close()
        self.output.extend(f"</{tag}>" for tag in reversed(self.stack))
        return "".join(self.output)


def sanitize_html(value: str) -> str:
    parser = LegalHTML()
    parser.feed(value)
    return parser.result()


class LegalInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notice: str = Field(default="", max_length=4000)
    body: str = Field(min_length=1, max_length=200000)
    effective_on: date


class LegalView(LegalInput):
    id: UUID
    slug: Slug
    created_at: datetime
    published_at: datetime | None
    published_html: str | None = None
    published_title: str | None = None
    published_notice: str | None = None
    variable_snapshot: dict[str, str | None] | None = None

    model_config = {"from_attributes": True}

    @field_validator("body", "published_html")
    @classmethod
    def safe_body(cls, value: str | None) -> str | None:
        # Historical revisions may predate the current allowlist.
        return sanitize_html(value) if value is not None else None


class LegalPage(BaseModel):
    items: list[LegalView]
    total: int


class LegalContent(BaseModel):
    title: str
    notice: str
    body: str
    effective_on: date
    legacy: bool = False


class PublicLegalView(LegalContent):
    id: UUID
    slug: Slug
    created_at: datetime
    published_at: datetime


class LegalVariable(BaseModel):
    id: str
    label: str
    description: str
    category: str
    source: str
    required: bool
    absent: str
    value: str | None
    custom: bool = False


def plain_text(value: str) -> str:
    if "<" in value or ">" in value:
        raise ValueError("Variable value must be plain text without angle brackets")
    return value


class CustomVariableInput(BaseModel):
    token: str = Field(pattern=r"^[a-z][a-z0-9_]{1,31}$")
    value: str = Field(min_length=1, max_length=2000)

    _plain = field_validator("value")(plain_text)


class CustomVariableUpdate(BaseModel):
    value: str = Field(min_length=1, max_length=2000)

    _plain = field_validator("value")(plain_text)


class LegalRefreshItem(BaseModel):
    slug: Slug
    status: Literal["published", "failed"]
    detail: str | None = None
    uses_tariff: bool = False
    uses_addons: bool = False


class LegalRefreshResult(BaseModel):
    items: list[LegalRefreshItem]


class LegalPreview(BaseModel):
    document: LegalContent
    unknown: list[str]
    invalid_links: list[str]
    split_tokens: list[str]
    missing: list[str]
    fingerprint: str


class PublishInput(BaseModel):
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


class HtmlInput(BaseModel):
    body: str = Field(max_length=200000)


@dataclass(frozen=True)
class Variable:
    label: str
    description: str
    category: str
    source: str
    absent: str = "Отсутствует"


SERVICE = "Сервис и цены"
IDENTITY = "Исполнитель"
CONTACT = "Контакты и адреса"
TAX = "Налоги"
REGISTRY = {
    "brand": Variable("Название сервиса", "Публичное название Lovrenta.", SERVICE, "branding"),
    "tariff": Variable(
        "Тарифы публикации", "Включённые цены в рублях на момент публикации.", SERVICE, "tariffs"
    ),
    "addons": Variable(
        "Дополнительные услуги",
        "Включённые платные правки и продления.",
        SERVICE,
        "tariffs",
        "Нет доступных услуг",
    ),
    "legal_name": Variable(
        "Полное наименование", "Наименование или ФИО исполнителя.", IDENTITY, "executor"
    ),
    "legal_short_name": Variable(
        "Сокращённое наименование", "Краткое имя исполнителя.", IDENTITY, "executor"
    ),
    "legal_type": Variable(
        "Правовая форма", "Организационно-правовая форма исполнителя.", IDENTITY, "executor"
    ),
    "inn": Variable("ИНН", "Идентификационный номер налогоплательщика.", IDENTITY, "executor"),
    "ogrn": Variable(
        "ОГРН или ОГРНИП",
        "Регистрационный номер организации или ИП.",
        IDENTITY,
        "executor",
        "Неприменимо",
    ),
    "kpp": Variable(
        "КПП", "Код постановки на учёт юридического лица.", IDENTITY, "executor", "Неприменимо"
    ),
    "legal_address": Variable(
        "Адрес исполнителя", "Публичный адрес исполнителя.", CONTACT, "executor"
    ),
    "postal_address": Variable(
        "Почтовый адрес", "Отдельный адрес для корреспонденции.", CONTACT, "executor"
    ),
    "email": Variable("Электронная почта", "Общий публичный email сервиса.", CONTACT, "branding"),
    "phone": Variable("Телефон", "Контактный номер исполнителя.", CONTACT, "executor"),
    "support": Variable(
        "Контакты поддержки", "Дополнительный публичный канал поддержки.", CONTACT, "executor"
    ),
    "support_telegram": Variable(
        "Telegram поддержки", "Общее публичное имя пользователя Telegram.", CONTACT, "branding"
    ),
    "website": Variable("Сайт", "Публичный HTTPS-адрес Lovrenta.", CONTACT, "executor"),
    "tax_regime": Variable(
        "Налоговый режим", "Подтверждённый владельцем налоговый режим.", TAX, "executor"
    ),
}
TOKEN = re.compile(r"\[\[([^\[\]\r\n]*)\]\]")
HISTORICAL = "Значение не зафиксировано"
TEMPLATE_TITLES: dict[Slug, str] = {
    "offer": "Публичная оферта",
    "privacy": "Политика обработки персональных данных",
    "consent": "Согласие на обработку персональных данных",
    "cookies": "Политика использования файлов cookies",
}


def token_ids(text: str) -> set[str]:
    return set(token_keys(text))


def token_keys(text: str) -> list[str]:
    return [match.group(1).strip() for match in TOKEN.finditer(text)]


def replace_tokens(
    text: str,
    values: Mapping[str, str | None] | None,
    registry: Mapping[str, Variable] | None = None,
) -> str:
    if values is None:
        return text
    known = REGISTRY if registry is None else registry

    def replace(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        variable = known.get(key)
        if variable is None:
            return match.group()
        return values.get(key) or variable.absent

    return TOKEN.sub(replace, text)


def price(row: Tariff) -> str:
    rubles, kopecks = divmod(row.amount_minor, 100)
    integer = f"{rubles:,}".replace(",", "\u00a0")
    return f"{row.label} — {integer}{f',{kopecks:02d}' if kopecks else ''} ₽"


async def current_variables(
    db: AsyncSession, *, lock: bool = False
) -> tuple[list[LegalVariable], list[str]]:
    brand = await branding_row(db, lock=lock)
    executor = executor_view(brand)
    query = select(Tariff).order_by(Tariff.id)
    rows = {
        row.id: row for row in await db.scalars(query.with_for_update(read=True) if lock else query)
    }
    addon_ids = [data[0] for data in PRODUCTS.values()]
    values = executor.model_dump(include=set(REGISTRY))
    values["legal_type"] = TYPE_LABELS.get(executor.legal_type) if executor.legal_type else None
    values["support_telegram"] = (
        f"@{executor.support_telegram}" if executor.support_telegram else None
    )
    values["brand"] = brand.name or "Lovrenta"
    values["tariff"] = (
        "; ".join(price(rows[key]) for key in (1, 6) if key in rows and rows[key].enabled) or None
    )
    values["addons"] = (
        "; ".join(price(rows[key]) for key in addon_ids if key in rows and rows[key].enabled)
        or None
    )
    builtin = [
        LegalVariable(
            id=key,
            label=spec.label,
            description=spec.description,
            category=spec.category,
            source=spec.source,
            required=key in executor.required_fields,
            absent=spec.absent,
            value=values.get(key),
        )
        for key, spec in REGISTRY.items()
    ]
    custom_rows = await db.scalars(select(LegalCustomVariable).order_by(LegalCustomVariable.token))
    custom = [
        LegalVariable(
            id=row.token,
            label=row.token,
            description="Своя переменная из админ-панели.",
            category="Свои переменные",
            source="admin",
            required=False,
            absent="Значение не задано",
            value=row.value,
            custom=True,
        )
        for row in custom_rows
    ]
    return builtin + custom, executor.missing_fields


def custom_registry(custom: Iterable[LegalVariable]) -> dict[str, Variable]:
    """Built-in variables plus admin-defined ones, used for rendering and checks."""
    return {
        **REGISTRY,
        **{
            item.id: Variable(
                label=item.label,
                description=item.description,
                category=item.category,
                source=item.source,
                absent=item.absent,
            )
            for item in custom
            if item.custom
        },
    }


def render_document(
    payload: LegalInput,
    values: Mapping[str, str | None],
    missing: list[str],
    registry: Mapping[str, Variable] | None = None,
) -> tuple[LegalPreview, dict[str, str | None]]:
    known = REGISTRY if registry is None else registry
    parser = LegalHTML(values, known)
    parser.feed(payload.body)
    body = parser.result()
    split = set(Counter(token_keys("".join(parser.text_parts))) - parser.tokens)
    tokens = set(parser.tokens) | token_ids(payload.notice) | token_ids(payload.title)
    document = LegalContent(
        body=body,
        title=replace_tokens(payload.title.strip(), values, known),
        notice=replace_tokens(payload.notice.strip(), values, known),
        effective_on=payload.effective_on,
    )
    snapshot = {key: values[key] for key in sorted(tokens & values.keys())}
    encoded = json.dumps([document.model_dump(mode="json"), snapshot], sort_keys=True).encode()
    return LegalPreview(
        document=document,
        unknown=sorted((tokens | parser.link_tokens | split) - known.keys()),
        invalid_links=sorted(parser.link_tokens),
        split_tokens=sorted(split),
        missing=missing,
        fingerprint=hashlib.sha256(encoded).hexdigest(),
    ), snapshot


def published_content(item: LegalRevision) -> LegalContent:
    if item.published_html is not None and item.published_title is not None:
        return LegalContent(
            title=item.published_title,
            body=item.published_html,
            notice=item.published_notice or "",
            effective_on=item.effective_on,
        )
    historical = {key: HISTORICAL for key in REGISTRY}
    old, used = render_document(
        LegalInput(
            title=item.title, notice=item.notice, body=item.body, effective_on=item.effective_on
        ),
        historical,
        [],
    )
    return old.document.model_copy(update={"legacy": bool(used)})


def active_revision(slug: Slug):
    return (
        select(LegalRevision)
        .where(
            LegalRevision.slug == slug,
            LegalRevision.published_at.is_not(None),
            LegalRevision.effective_on <= datetime.now(UTC).date(),
        )
        .order_by(
            LegalRevision.effective_on.desc(),
            LegalRevision.published_at.desc(),
            LegalRevision.id.desc(),
        )
        .limit(1)
    )


@router.get("/legal/{slug}")
@router.get("/legal/{slug}/revisions/{revision_id}")
async def public_document(slug: Slug, revision_id: UUID | None = None) -> PublicLegalView:
    query = active_revision(slug)
    if revision_id:
        query = query.where(LegalRevision.id == revision_id)
    async with sessions() as db:
        item = await db.scalar(query)
        if item is None or item.published_at is None:
            raise HTTPException(404, "Document not published")
        return PublicLegalView(
            **published_content(item).model_dump(),
            id=item.id,
            slug=slug,
            created_at=item.created_at,
            published_at=item.published_at,
        )


@router.get("/admin/legal-variables")
async def variables(_: Actor, response: Response) -> list[LegalVariable]:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        return (await current_variables(db))[0]


@router.post(
    "/admin/legal-variables",
    response_model=LegalVariable,
    status_code=201,
    dependencies=[Depends(same_origin)],
)
async def create_variable(payload: CustomVariableInput, actor: Actor) -> LegalVariable:
    if payload.token in REGISTRY:
        raise HTTPException(422, "Встроенную переменную нельзя переименовать")
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        if await db.scalar(
            select(LegalCustomVariable).where(LegalCustomVariable.token == payload.token)
        ):
            raise HTTPException(409, "Такой токен уже существует")
        row = LegalCustomVariable(token=payload.token, value=payload.value.strip())
        db.add(row)
        await db.flush()
        record(db, actor, "legal.variable.created", row.token)
        return LegalVariable(
            id=row.token,
            label=row.token,
            description="Своя переменная из админ-панели.",
            category="Свои переменные",
            source="admin",
            required=False,
            absent="Значение не задано",
            value=row.value,
            custom=True,
        )


@router.put(
    "/admin/legal-variables/{token}",
    response_model=LegalVariable,
    dependencies=[Depends(same_origin)],
)
async def update_variable(token: str, payload: CustomVariableUpdate, actor: Actor) -> LegalVariable:
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,31}", token):
        raise HTTPException(422, "Некорректный токен переменной")
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(LegalCustomVariable).where(LegalCustomVariable.token == token).with_for_update()
        )
        if row is None:
            raise HTTPException(404, "Переменная не найдена")
        row.value = payload.value.strip()
        row.updated_at = datetime.now(UTC)
        await db.flush()
        record(db, actor, "legal.variable.updated", row.token)
        return LegalVariable(
            id=row.token,
            label=row.token,
            description="Своя переменная из админ-панели.",
            category="Свои переменные",
            source="admin",
            required=False,
            absent="Значение не задано",
            value=row.value,
            custom=True,
        )


@router.delete(
    "/admin/legal-variables/{token}",
    status_code=204,
    dependencies=[Depends(same_origin)],
)
async def delete_variable(token: str, actor: Actor) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,31}", token):
        raise HTTPException(422, "Некорректный токен переменной")
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(
            select(LegalCustomVariable).where(LegalCustomVariable.token == token).with_for_update()
        )
        if row is None:
            raise HTTPException(404, "Переменная не найдена")
        await db.delete(row)
        await db.flush()
        record(db, actor, "legal.variable.deleted", token)


@router.get("/admin/legal/{slug}/template")
async def commercial_template(slug: Slug, _: Actor) -> LegalInput:
    body = (Path(__file__).with_name("legal_templates") / f"{slug}.html").read_text(
        encoding="utf-8"
    )
    return LegalInput(
        title=TEMPLATE_TITLES[slug], body=sanitize_html(body), effective_on=datetime.now(UTC).date()
    )


@router.post("/admin/legal-html", dependencies=[Depends(same_origin)])
async def clean_html(payload: HtmlInput, _: Actor) -> HtmlInput:
    return HtmlInput(body=sanitize_html(payload.body))


@router.post("/admin/legal/{slug}/preview", dependencies=[Depends(same_origin)])
async def preview(slug: Slug, payload: LegalInput, _: Actor) -> LegalPreview:
    async with sessions() as db:
        variables, missing = await current_variables(db)
        return render_document(
            payload,
            {item.id: item.value for item in variables},
            missing,
            registry=custom_registry(variables),
        )[0]


@router.post(
    "/admin/legal/refresh-all",
    response_model=LegalRefreshResult,
    dependencies=[Depends(same_origin)],
)
async def refresh_all(actor: Actor) -> LegalRefreshResult:
    # Registered before the {slug} routes: FastAPI matches routes in order and
    # would otherwise capture "refresh-all" as a slug and answer 422.
    items = [await refresh_document(slug, actor) for slug in TEMPLATE_TITLES]
    return LegalRefreshResult(items=items)


@router.get("/admin/legal/{slug}", response_model=LegalPage | list[LegalView])
async def history(
    slug: Slug,
    _: Actor,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    include_total: bool = False,
) -> LegalPage | list[LegalView]:
    query = select(LegalRevision).where(LegalRevision.slug == slug)
    async with sessions() as db:
        rows = await db.scalars(
            query.order_by(LegalRevision.created_at.desc(), LegalRevision.id.desc())
            .offset(offset)
            .limit(limit)
        )
        items = [LegalView.model_validate(item) for item in rows]
        if not include_total:
            return items
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        return LegalPage(items=items, total=total)


@router.post(
    "/admin/legal/{slug}",
    response_model=LegalView,
    status_code=201,
    dependencies=[Depends(same_origin)],
)
async def save_draft(slug: Slug, payload: LegalInput, actor: Actor) -> LegalView:
    parser = LegalHTML()
    parser.feed(payload.body)
    body = parser.result()
    title = payload.title.strip()
    if not title or not body.strip():
        raise HTTPException(422, "Document title and body are required")
    if parser.link_tokens:
        raise HTTPException(422, {"invalid_links": sorted(parser.link_tokens)})
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        item = LegalRevision(
            slug=slug,
            title=title,
            notice=payload.notice.strip(),
            body=body,
            effective_on=payload.effective_on,
        )
        db.add(item)
        await db.flush()
        record(db, actor, "legal.draft", f"{slug}:{item.id}")
        return LegalView.model_validate(item)


@router.post(
    "/admin/legal/{slug}/{revision_id}/publish",
    response_model=LegalView,
    dependencies=[Depends(same_origin)],
)
async def publish(
    slug: Slug, revision_id: UUID, actor: Actor, payload: PublishInput | None = None
) -> LegalView:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        item = await db.scalar(
            select(LegalRevision)
            .where(LegalRevision.id == revision_id, LegalRevision.slug == slug)
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404, "Revision not found")
        if item.published_at is None:
            variables, missing = await current_variables(db, lock=True)
            result, snapshot = render_document(
                LegalView.model_validate(item),
                {variable.id: variable.value for variable in variables},
                missing,
                registry=custom_registry(variables),
            )
            if result.unknown or result.invalid_links or result.split_tokens or result.missing:
                raise HTTPException(422, result.model_dump(exclude={"document", "fingerprint"}))
            if payload is not None and payload.fingerprint != result.fingerprint:
                raise HTTPException(409, "Preview is stale")
            item.published_html = result.document.body
            item.published_title = result.document.title
            item.published_notice = result.document.notice
            item.variable_snapshot = snapshot
            item.published_at = datetime.now(UTC)
            record(db, actor, "legal.publish", f"{slug}:{revision_id}")
            await db.flush()
        return LegalView.model_validate(item)


def refresh_issues(result: LegalPreview, missing: list[str]) -> str | None:
    parts = [
        (label, ", ".join(values))
        for label, values in (
            ("Неизвестные переменные", result.unknown),
            ("Переменные в адресах ссылок", result.invalid_links),
            ("Разделённые переменные", result.split_tokens),
            ("Заполните реквизиты", missing),
        )
        if values
    ]
    return "; ".join(f"{label}: {values}" for label, values in parts) or None


async def refresh_document(slug: Slug, actor: AccountView) -> LegalRefreshItem:
    today = datetime.now(UTC).date()
    async with sessions() as db:
        base = await db.scalar(
            select(LegalRevision)
            .where(LegalRevision.slug == slug)
            .order_by(
                LegalRevision.published_at.desc().nullslast(),
                LegalRevision.created_at.desc(),
                LegalRevision.id.desc(),
            )
            .limit(1)
        )
        if base is None:
            return LegalRefreshItem(slug=slug, status="failed", detail="Редакций пока нет")
        variables, missing = await current_variables(db)
        result, snapshot = render_document(
            LegalInput(
                title=base.title,
                notice=base.notice,
                body=base.body,
                effective_on=today,
            ),
            {variable.id: variable.value for variable in variables},
            missing,
            registry=custom_registry(variables),
        )
    used = token_ids(base.body)
    item = LegalRefreshItem(
        slug=slug,
        status="failed",
        uses_tariff="tariff" in used,
        uses_addons="addons" in used,
    )
    detail = refresh_issues(result, missing)
    if detail is not None:
        item.detail = detail
        return item
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        revision = LegalRevision(
            slug=slug,
            title=base.title,
            notice=base.notice,
            body=base.body,
            effective_on=today,
        )
        db.add(revision)
        await db.flush()
        revision.published_html = result.document.body
        revision.published_title = result.document.title
        revision.published_notice = result.document.notice
        revision.variable_snapshot = snapshot
        revision.published_at = datetime.now(UTC)
        record(db, actor, "legal.refresh", f"{slug}:{revision.id}")
    item.status = "published"
    return item
