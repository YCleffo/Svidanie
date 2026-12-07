"""Private support tickets, messages and bounded download-only attachments."""

import base64
import binascii
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from anyio import CapacityLimiter, fail_after, to_thread
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, defer, mapped_column

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.auth.security import token_digest
from app.db import Base
from app.identity.models import Creator, CreatorSession
from app.identity.router import COOKIE, CreatorView, me, read_cookie
from app.identity.telegram_notifications import enqueue
from app.media.processing import normalize_image

router = APIRouter(prefix="/api", tags=["support"])
Owner = Annotated[CreatorView, Depends(me)]
Status = Literal["waiting_operator", "waiting_user", "closed"]
Category = Literal["general", "payment", "technical", "privacy"]
MAX_FILE = 5 * 1024**2
MAX_BODY = 7 * 1024**2
MAX_STORAGE = 50 * 1024**2
MAX_MESSAGES = 250
MAX_TICKETS = 50
upload_slots = CapacityLimiter(3)


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    __table_args__ = (
        UniqueConstraint("creator_id", "request_id", name="uq_support_ticket_request"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), index=True
    )
    request_id: Mapped[UUID]
    subject: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(24), index=True)
    assigned_to: Mapped[UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class SupportMessage(Base):
    __tablename__ = "support_messages"
    __table_args__ = (
        UniqueConstraint("ticket_id", "request_id", name="uq_support_message_request"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    ticket_id: Mapped[UUID] = mapped_column(
        ForeignKey("support_tickets.id", ondelete="CASCADE"), index=True
    )
    request_id: Mapped[UUID]
    sender: Mapped[str] = mapped_column(String(10))
    operator_id: Mapped[UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SupportAttachment(Base):
    __tablename__ = "support_attachments"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    message_id: Mapped[UUID] = mapped_column(
        ForeignKey("support_messages.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(180))
    mime: Mapped[str] = mapped_column(String(40))
    size: Mapped[int] = mapped_column(Integer)
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


class AttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=180)
    mime: Literal["image/jpeg", "image/png", "image/webp", "application/pdf", "text/plain"]
    data: str = Field(min_length=1, max_length=6990508)


class MessageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    body: str = Field(default="", max_length=8000)
    attachments: list[AttachmentInput] = Field(default_factory=list[AttachmentInput], max_length=3)


class TicketInput(MessageInput):
    subject: str = Field(min_length=1, max_length=160)
    category: Category = "general"


class TicketView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    subject: str
    category: Category
    status: Status
    assigned_to: UUID | None
    created_at: datetime
    updated_at: datetime


class OperatorTicket(TicketView):
    creator_id: UUID
    creator_name: str


class AttachmentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    mime: str
    size: int


class MessageView(BaseModel):
    id: UUID
    request_id: UUID
    sender: Literal["user", "operator"]
    body: str
    created_at: datetime
    attachments: list[AttachmentView]


class Thread(BaseModel):
    ticket: TicketView
    messages: list[MessageView]


class OperatorThread(BaseModel):
    ticket: OperatorTicket
    messages: list[MessageView]


class OperatorTicketPage(BaseModel):
    items: list[OperatorTicket]
    total: int


class StateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["closed", "waiting_operator", "waiting_user"]


class AssignInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assigned: bool


async def read_payload[T: BaseModel](request: Request, model: type[T]) -> T:
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Expected JSON")
    raw = bytearray()
    try:
        with fail_after(30):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_BODY:
                    raise HTTPException(413, "Request too large")
                raw.extend(chunk)
    except TimeoutError as exc:
        raise HTTPException(408, "Upload timed out") from exc
    try:
        return model.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(422, "Invalid support message") from exc


def prepare_files(payload: MessageInput) -> list[tuple[str, str, bytes]]:
    result: list[tuple[str, str, bytes]] = []
    total = 0
    for item in payload.attachments:
        name = item.name.replace("\\", "/").rsplit("/", 1)[-1].strip()
        if not name or any(ord(char) < 32 or ord(char) == 127 for char in name):
            raise HTTPException(422, "Invalid filename")
        try:
            content = base64.b64decode(item.data, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(422, "Invalid attachment encoding") from exc
        total += len(content)
        if not content or total > MAX_FILE:
            raise HTTPException(413, "Attachments exceed 5 MiB")
        mime = item.mime
        if mime.startswith("image/"):
            try:
                content = normalize_image(content)
            except (ValueError, OSError, Warning, Image.DecompressionBombError) as exc:
                raise HTTPException(422, "Invalid image") from exc
            mime = "image/webp"
            name = name.rsplit(".", 1)[0][:175] + ".webp"
        elif mime == "application/pdf":
            if not content.startswith(b"%PDF-"):
                raise HTTPException(422, "Invalid PDF")
            if not name.lower().endswith(".pdf"):
                name = name[:176] + ".pdf"
        else:
            try:
                content.decode("utf-8")
            except UnicodeError as exc:
                raise HTTPException(422, "Text must be UTF-8") from exc
            if b"\x00" in content:
                raise HTTPException(422, "Invalid text")
            if not name.lower().endswith(".txt"):
                name = name[:176] + ".txt"
        result.append((name, mime, content))
    if sum(len(item[2]) for item in result) > MAX_FILE:
        raise HTTPException(413, "Attachments exceed 5 MiB")
    if not payload.body.strip() and not result:
        raise HTTPException(422, "Message is empty")
    return result


async def prepare(payload: MessageInput) -> list[tuple[str, str, bytes]]:
    if upload_slots.borrowed_tokens >= upload_slots.total_tokens:
        raise HTTPException(429, "Support processor busy")
    return await to_thread.run_sync(prepare_files, payload, limiter=upload_slots)


async def lock_owner(db: AsyncSession, request: Request, owner: CreatorView) -> None:
    creator = await db.scalar(select(Creator.id).where(Creator.id == owner.id).with_for_update())
    token = read_cookie(request, COOKIE)
    if creator is None or token is None:
        raise HTTPException(401, "Authentication required")
    session = await db.scalar(
        select(CreatorSession.token_hash).where(
            CreatorSession.creator_id == owner.id,
            CreatorSession.token_hash == token_digest(token),
            CreatorSession.expires_at > datetime.now(UTC),
        )
    )
    if session is None:
        raise HTTPException(401, "Authentication required")


async def ticket_for(
    db: AsyncSession, ticket_id: UUID, owner_id: UUID | None = None, *, lock: bool = False
) -> SupportTicket:
    query = select(SupportTicket).where(SupportTicket.id == ticket_id)
    if owner_id is not None:
        query = query.where(SupportTicket.creator_id == owner_id)
    if lock:
        query = query.with_for_update()
    ticket = await db.scalar(query)
    if ticket is None:
        raise HTTPException(404, "Support ticket not found")
    return ticket


async def operator_view(db: AsyncSession, ticket: SupportTicket) -> OperatorTicket:
    name = await db.scalar(select(Creator.display_name).where(Creator.id == ticket.creator_id))
    return OperatorTicket(
        **TicketView.model_validate(ticket).model_dump(),
        creator_id=ticket.creator_id,
        creator_name=name or "",
    )


async def messages(db: AsyncSession, ticket_id: UUID) -> list[MessageView]:
    rows = list(
        await db.scalars(
            select(SupportMessage)
            .where(SupportMessage.ticket_id == ticket_id)
            .order_by(SupportMessage.created_at, SupportMessage.id)
        )
    )
    files = list(
        await db.scalars(
            select(SupportAttachment)
            .options(defer(SupportAttachment.content))
            .join(SupportMessage, SupportAttachment.message_id == SupportMessage.id)
            .where(SupportMessage.ticket_id == ticket_id)
            .order_by(SupportAttachment.id)
        )
    )
    grouped: dict[UUID, list[AttachmentView]] = {}
    for item in files:
        grouped.setdefault(item.message_id, []).append(AttachmentView.model_validate(item))
    return [
        MessageView(
            id=item.id,
            request_id=item.request_id,
            sender="user" if item.sender == "user" else "operator",
            body=item.body,
            created_at=item.created_at,
            attachments=grouped.get(item.id, []),
        )
        for item in rows
    ]


async def user_thread(db: AsyncSession, ticket: SupportTicket) -> Thread:
    return Thread(ticket=TicketView.model_validate(ticket), messages=await messages(db, ticket.id))


async def admin_thread(db: AsyncSession, ticket: SupportTicket) -> OperatorThread:
    return OperatorThread(
        ticket=await operator_view(db, ticket), messages=await messages(db, ticket.id)
    )


async def add_message(
    db: AsyncSession,
    ticket: SupportTicket,
    payload: MessageInput,
    files: list[tuple[str, str, bytes]],
    operator_id: UUID | None = None,
) -> None:
    sender = "operator" if operator_id else "user"
    existing = await db.scalar(
        select(SupportMessage).where(
            SupportMessage.ticket_id == ticket.id, SupportMessage.request_id == payload.request_id
        )
    )
    if existing is not None:
        if existing.sender != sender or existing.operator_id != operator_id:
            raise HTTPException(409, "Request id already used")
        return
    if ticket.status == "closed":
        raise HTTPException(409, "Ticket is closed")
    count = (
        await db.scalar(
            select(func.count())
            .select_from(SupportMessage)
            .where(SupportMessage.ticket_id == ticket.id)
        )
        or 0
    )
    if count >= MAX_MESSAGES:
        raise HTTPException(409, "Ticket message limit reached")
    total = (
        await db.scalar(
            select(func.coalesce(func.sum(SupportAttachment.size), 0))
            .join(SupportMessage, SupportMessage.id == SupportAttachment.message_id)
            .join(SupportTicket, SupportTicket.id == SupportMessage.ticket_id)
            .where(SupportTicket.creator_id == ticket.creator_id)
        )
        or 0
    )
    if total + sum(len(item[2]) for item in files) > MAX_STORAGE:
        raise HTTPException(409, "Support storage limit reached")
    now = datetime.now(UTC)
    row = SupportMessage(
        id=uuid4(),
        ticket_id=ticket.id,
        request_id=payload.request_id,
        sender=sender,
        operator_id=operator_id,
        body=payload.body.strip(),
        created_at=now,
    )
    db.add(row)
    await db.flush()
    for name, mime, content in files:
        db.add(
            SupportAttachment(
                message_id=row.id, name=name, mime=mime, size=len(content), content=content
            )
        )
    ticket.updated_at = now
    ticket.status = "waiting_user" if operator_id else "waiting_operator"
    await db.flush()


@router.get("/support/tickets", response_model=list[TicketView])
async def list_tickets(owner: Owner, response: Response) -> list[TicketView]:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        rows = await db.scalars(
            select(SupportTicket)
            .where(SupportTicket.creator_id == owner.id)
            .order_by(SupportTicket.updated_at.desc(), SupportTicket.id.desc())
            .limit(MAX_TICKETS)
        )
        return [TicketView.model_validate(row) for row in rows]


@router.post(
    "/support/tickets", response_model=Thread, status_code=201, dependencies=[Depends(same_origin)]
)
async def create_ticket(request: Request, owner: Owner, response: Response) -> Thread:
    response.headers["Cache-Control"] = "no-store"
    payload = await read_payload(request, TicketInput)
    subject = payload.subject.strip()
    if not subject:
        raise HTTPException(422, "Subject is required")
    files = await prepare(payload)
    async with sessions() as db, db.begin():
        await lock_owner(db, request, owner)
        existing = await db.scalar(
            select(SupportTicket).where(
                SupportTicket.creator_id == owner.id, SupportTicket.request_id == payload.request_id
            )
        )
        if existing is not None:
            return await user_thread(db, existing)
        count = (
            await db.scalar(
                select(func.count())
                .select_from(SupportTicket)
                .where(SupportTicket.creator_id == owner.id)
            )
            or 0
        )
        if count >= MAX_TICKETS:
            raise HTTPException(409, "Ticket limit reached")
        recent = (
            await db.scalar(
                select(func.count())
                .select_from(SupportTicket)
                .where(
                    SupportTicket.creator_id == owner.id,
                    SupportTicket.created_at >= datetime.now(UTC) - timedelta(hours=1),
                )
            )
            or 0
        )
        if recent >= 5:
            raise HTTPException(429, "Too many new tickets")
        now = datetime.now(UTC)
        ticket = SupportTicket(
            id=uuid4(),
            creator_id=owner.id,
            request_id=payload.request_id,
            subject=subject,
            category=payload.category,
            status="waiting_operator",
            created_at=now,
            updated_at=now,
        )
        db.add(ticket)
        await db.flush()
        await add_message(db, ticket, payload, files)
        return await user_thread(db, ticket)


@router.get("/support/tickets/{ticket_id}", response_model=Thread)
async def get_ticket(ticket_id: UUID, owner: Owner, response: Response) -> Thread:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        return await user_thread(db, await ticket_for(db, ticket_id, owner.id))


@router.post(
    "/support/tickets/{ticket_id}/messages",
    response_model=Thread,
    dependencies=[Depends(same_origin)],
)
async def reply(ticket_id: UUID, request: Request, owner: Owner, response: Response) -> Thread:
    response.headers["Cache-Control"] = "no-store"
    payload = await read_payload(request, MessageInput)
    files = await prepare(payload)
    async with sessions() as db, db.begin():
        await lock_owner(db, request, owner)
        ticket = await ticket_for(db, ticket_id, owner.id, lock=True)
        await add_message(db, ticket, payload, files)
        return await user_thread(db, ticket)


@router.put(
    "/support/tickets/{ticket_id}/status",
    response_model=Thread,
    dependencies=[Depends(same_origin)],
)
async def user_status(
    ticket_id: UUID, payload: StateInput, request: Request, owner: Owner, response: Response
) -> Thread:
    response.headers["Cache-Control"] = "no-store"
    if payload.status == "waiting_user":
        raise HTTPException(422, "Unsupported user status")
    async with sessions() as db, db.begin():
        await lock_owner(db, request, owner)
        ticket = await ticket_for(db, ticket_id, owner.id, lock=True)
        if payload.status == "waiting_operator" and ticket.status != "closed":
            raise HTTPException(409, "Only closed tickets can be reopened")
        ticket.status = payload.status
        ticket.updated_at = datetime.now(UTC)
        await db.flush()
        return await user_thread(db, ticket)


@router.get("/admin/support/tickets", response_model=OperatorTicketPage | list[OperatorTicket])
async def admin_list(
    _: Actor,
    response: Response,
    status: Status | None = None,
    category: Category | None = None,
    search: Annotated[str, Query(max_length=100)] = "",
    assigned: Literal["all", "mine", "unassigned"] = "all",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    include_total: bool = False,
) -> OperatorTicketPage | list[OperatorTicket]:
    response.headers["Cache-Control"] = "no-store"
    query = select(SupportTicket, Creator.display_name).join(
        Creator, Creator.id == SupportTicket.creator_id
    )
    if status:
        query = query.where(SupportTicket.status == status)
    if category:
        query = query.where(SupportTicket.category == category)
    if search.strip():
        query = query.where(SupportTicket.subject.icontains(search.strip(), autoescape=True))
    if assigned == "mine":
        query = query.where(SupportTicket.assigned_to == _.id)
    elif assigned == "unassigned":
        query = query.where(SupportTicket.assigned_to.is_(None))
    async with sessions() as db:
        rows = await db.execute(
            query.order_by(SupportTicket.updated_at.desc(), SupportTicket.id.desc())
            .offset(offset)
            .limit(limit)
        )
        items = [
            OperatorTicket(
                **TicketView.model_validate(ticket).model_dump(),
                creator_id=ticket.creator_id,
                creator_name=name,
            )
            for ticket, name in rows
        ]
        if not include_total:
            return items
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        return OperatorTicketPage(items=items, total=total)


@router.get("/admin/support/tickets/{ticket_id}", response_model=OperatorThread)
async def admin_get(ticket_id: UUID, _: Actor, response: Response) -> OperatorThread:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        return await admin_thread(db, await ticket_for(db, ticket_id))


async def lock_admin_ticket(db: AsyncSession, ticket_id: UUID) -> SupportTicket:
    # Match creator deletion and user sends: creator -> ticket.
    creator_id = await db.scalar(
        select(SupportTicket.creator_id).where(SupportTicket.id == ticket_id)
    )
    if creator_id is None:
        raise HTTPException(404, "Support ticket not found")
    await db.scalar(select(Creator.id).where(Creator.id == creator_id).with_for_update())
    return await ticket_for(db, ticket_id, lock=True)


@router.post(
    "/admin/support/tickets/{ticket_id}/messages",
    response_model=OperatorThread,
    dependencies=[Depends(same_origin)],
)
async def admin_reply(
    ticket_id: UUID, request: Request, actor: Actor, response: Response
) -> OperatorThread:
    response.headers["Cache-Control"] = "no-store"
    payload = await read_payload(request, MessageInput)
    files = await prepare(payload)
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        ticket = await lock_admin_ticket(db, ticket_id)
        previous = await db.scalar(
            select(SupportMessage.id).where(
                SupportMessage.ticket_id == ticket.id,
                SupportMessage.request_id == payload.request_id,
            )
        )
        await add_message(db, ticket, payload, files, actor.id)
        if previous is None:
            if ticket.assigned_to is None:
                ticket.assigned_to = actor.id
            record(db, actor, "support.reply", str(ticket.id))
            await enqueue(
                db, ticket.creator_id, f"support:{ticket.id}:{payload.request_id}", "support_reply"
            )
        return await admin_thread(db, ticket)


@router.put(
    "/admin/support/tickets/{ticket_id}/status",
    response_model=OperatorThread,
    dependencies=[Depends(same_origin)],
)
async def admin_status(
    ticket_id: UUID, payload: StateInput, actor: Actor, response: Response
) -> OperatorThread:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        ticket = await lock_admin_ticket(db, ticket_id)
        ticket.status = payload.status
        ticket.updated_at = datetime.now(UTC)
        record(db, actor, "support.status", str(ticket.id), payload.status)
        await db.flush()
        return await admin_thread(db, ticket)


@router.put(
    "/admin/support/tickets/{ticket_id}/assignment",
    response_model=OperatorThread,
    dependencies=[Depends(same_origin)],
)
async def assign(
    ticket_id: UUID, payload: AssignInput, actor: Actor, response: Response
) -> OperatorThread:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        ticket = await lock_admin_ticket(db, ticket_id)
        if payload.assigned and ticket.assigned_to not in (None, actor.id):
            raise HTTPException(409, "Ticket already assigned")
        if not payload.assigned and ticket.assigned_to != actor.id:
            raise HTTPException(409, "Only assigned operator can release")
        ticket.assigned_to = actor.id if payload.assigned else None
        record(db, actor, "support.assignment", str(ticket.id), str(payload.assigned))
        await db.flush()
        return await admin_thread(db, ticket)


async def download_file(
    ticket_id: UUID, attachment_id: UUID, owner_id: UUID | None = None
) -> Response:
    from urllib.parse import quote

    async with sessions() as db:
        await ticket_for(db, ticket_id, owner_id)
        row = (
            await db.execute(
                select(SupportAttachment.name, SupportAttachment.content)
                .join(SupportMessage, SupportMessage.id == SupportAttachment.message_id)
                .where(SupportMessage.ticket_id == ticket_id, SupportAttachment.id == attachment_id)
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(404, "Attachment not found")
        name, content = row
        return Response(
            content,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": "attachment; filename*=UTF-8''" + quote(name, safe=""),
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )


@router.get("/support/tickets/{ticket_id}/attachments/{attachment_id}")
async def user_download(ticket_id: UUID, attachment_id: UUID, owner: Owner) -> Response:
    return await download_file(ticket_id, attachment_id, owner.id)


@router.get("/admin/support/tickets/{ticket_id}/attachments/{attachment_id}")
async def admin_download(ticket_id: UUID, attachment_id: UUID, _: Actor) -> Response:
    return await download_file(ticket_id, attachment_id)


Index(
    "ix_support_tickets_creator_updated_id",
    SupportTicket.creator_id,
    SupportTicket.updated_at,
    SupportTicket.id,
)

Index("ix_support_tickets_updated_id", SupportTicket.updated_at, SupportTicket.id)

Index(
    "ix_support_messages_ticket_created_id",
    SupportMessage.ticket_id,
    SupportMessage.created_at,
    SupportMessage.id,
)
