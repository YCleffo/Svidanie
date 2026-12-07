"""Versioned legal documents and administrative publishing."""

from datetime import UTC, date, datetime
from html import escape
from html.parser import HTMLParser
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Date, DateTime, String, Text, Uuid, func, select
from sqlalchemy.orm import Mapped, mapped_column

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.db import Base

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
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.output: list[str] = []
        self.stack: list[str] = []
        self.skipped: list[str] = []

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
        attributes = ""
        if tag == "a":
            href = next((value for key, value in attrs if key == "href" and value), None)
            if href and safe_href(href):
                attributes = f' href="{escape(href, quote=True)}" rel="noopener noreferrer"'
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
            while self.stack:
                closing = self.stack.pop()
                self.output.append(f"</{closing}>")
                if closing == tag:
                    break

    def handle_data(self, data: str) -> None:
        if not self.skipped:
            self.output.append(escape(data, quote=False))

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

    model_config = {"from_attributes": True}

    @field_validator("body")
    @classmethod
    def safe_body(cls, value: str) -> str:
        # Historical revisions may predate the current allowlist.
        return sanitize_html(value)


class LegalPage(BaseModel):
    items: list[LegalView]
    total: int


@router.get("/legal/{slug}", response_model=LegalView)
async def public_document(slug: Slug) -> LegalView:
    async with sessions() as db:
        item = await db.scalar(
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
        if item is None:
            raise HTTPException(404, "Document not published")
        return LegalView.model_validate(item)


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
    body = sanitize_html(payload.body)
    title = payload.title.strip()
    if not title or not body.strip():
        raise HTTPException(422, "Document title and body are required")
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
async def publish(slug: Slug, revision_id: UUID, actor: Actor) -> LegalView:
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
            item.published_at = datetime.now(UTC)
            record(db, actor, "legal.publish", f"{slug}:{revision_id}")
            await db.flush()
        return LegalView.model_validate(item)
