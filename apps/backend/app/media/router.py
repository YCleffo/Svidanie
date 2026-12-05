from datetime import UTC, datetime, timedelta
from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory
from typing import Annotated
from uuid import UUID, uuid4, uuid5

from anyio import CapacityLimiter, fail_after, to_thread
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel
from sqlalchemy import String, cast, func, or_, select

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.branding.models import Branding
from app.config import settings
from app.identity.models import Creator
from app.identity.router import CreatorView, me
from app.invitations.attachments import referenced
from app.media.models import MediaAsset
from app.media.processing import LIMITS, MIMES, Kind, normalize

router = APIRouter(prefix="/api", tags=["media"])
Owner = Annotated[CreatorView, Depends(me)]
Admin = Annotated[AccountView, Depends(current_account)]
limiter = CapacityLimiter(2)
QUOTA = 200 * 1024**2


class AssetView(BaseModel):
    id: UUID
    kind: str
    mime: str
    size: int
    expires_at: datetime
    creator_id: UUID


class AdminMediaPage(BaseModel):
    items: list[AssetView]
    total: int


def view(row: MediaAsset) -> AssetView:
    return AssetView(
        id=row.id,
        kind=row.kind,
        mime=row.mime,
        size=row.size,
        expires_at=row.expires_at,
        creator_id=row.creator_id,
    )


def path(asset_id: UUID) -> Path:
    return Path(settings.media_root) / asset_id.hex


def process(raw: bytes, kind: Kind) -> bytes:
    with TemporaryDirectory() as directory:
        return normalize(raw, kind, Path(directory))


@router.post("/media/{kind}", status_code=201, dependencies=[Depends(same_origin)])
async def upload(
    kind: Kind,
    request: Request,
    owner: Owner,
    request_id: Annotated[UUID | None, Header(alias="Idempotency-Key")] = None,
) -> AssetView:
    asset_id = uuid5(owner.id, f"loventra:media:{request_id}") if request_id else uuid4()
    async with sessions() as db:
        if request_id:
            existing = await db.get(MediaAsset, asset_id)
            if existing is not None:
                if existing.creator_id != owner.id or existing.kind != kind:
                    raise HTTPException(409, "Upload key unavailable")
                if not path(existing.id).is_file():
                    raise HTTPException(409, "Uploaded file unavailable")
                return view(existing)
        branding = await db.get(Branding, 1)
        if branding is None or not branding.media_enabled:
            raise HTTPException(403, "Media disabled")
        # Cheap quota rejection before allocating a decoder slot.
        count, total = (
            await db.execute(
                select(func.count(), func.coalesce(func.sum(MediaAsset.size), 0)).where(
                    MediaAsset.creator_id == owner.id
                )
            )
        ).one()
        if count >= 20 or total >= QUOTA:
            raise HTTPException(409, "Media quota exceeded")
    if request.headers.get("content-type", "").split(";")[0] != "application/octet-stream":
        raise HTTPException(415, "Expected binary body")
    if limiter.borrowed_tokens >= limiter.total_tokens:
        raise HTTPException(429, "Media processor busy")
    async with limiter:
        raw = bytearray()
        try:
            with fail_after(30):
                async for chunk in request.stream():
                    if len(raw) + len(chunk) > LIMITS[kind]:
                        raise HTTPException(413, "File too large")
                    raw.extend(chunk)
        except TimeoutError as exc:
            raise HTTPException(408, "Upload timed out") from exc
        try:
            data = await to_thread.run_sync(process, bytes(raw), kind)
        except (
            ValueError,
            OSError,
            RuntimeError,
            Warning,
            SubprocessError,
            Image.DecompressionBombError,
        ) as exc:
            # Decoder errors are intentionally not exposed to clients.
            raise HTTPException(422, "Invalid or unsupported media") from exc
        destination = path(asset_id)
        now = datetime.now(UTC)
        async with sessions() as db, db.begin():
            creator = await db.scalar(
                select(Creator).where(Creator.id == owner.id).with_for_update()
            )
            if creator is None:
                raise HTTPException(401, "Authentication required")
            if request_id:
                existing = await db.get(MediaAsset, asset_id)
                if existing is not None:
                    if existing.creator_id != owner.id or existing.kind != kind:
                        raise HTTPException(409, "Upload key unavailable")
                    if not destination.is_file():
                        raise HTTPException(409, "Uploaded file unavailable")
                    return view(existing)
            total = (
                await db.scalar(
                    select(func.coalesce(func.sum(MediaAsset.size), 0)).where(
                        MediaAsset.creator_id == owner.id
                    )
                )
                or 0
            )
            count = (
                await db.scalar(
                    select(func.count())
                    .select_from(MediaAsset)
                    .where(MediaAsset.creator_id == owner.id)
                )
                or 0
            )
            if total + len(data) > QUOTA or count >= 20:
                raise HTTPException(409, "Media quota exceeded")
            await to_thread.run_sync(destination.write_bytes, data)
            row = MediaAsset(
                id=asset_id,
                creator_id=owner.id,
                kind=kind,
                mime=MIMES[kind],
                size=len(data),
                created_at=now,
                expires_at=now + timedelta(hours=24),
            )
            db.add(row)
            return view(row)


@router.get("/media")
async def listing(owner: Owner) -> list[AssetView]:
    async with sessions() as db:
        rows = await db.scalars(
            select(MediaAsset)
            .where(
                MediaAsset.creator_id == owner.id,
                or_(
                    MediaAsset.expires_at > datetime.now(UTC),
                    referenced(),
                ),
            )
            .order_by(MediaAsset.created_at.desc())
            .limit(20)
        )
        return [view(row) for row in rows]


@router.get("/media/{asset_id}/content")
async def content(asset_id: UUID, owner: Owner) -> FileResponse:
    async with sessions() as db:
        row = await db.get(MediaAsset, asset_id)
        if row is None or row.creator_id != owner.id:
            raise HTTPException(404, "Media not found")
        if row.expires_at <= datetime.now(UTC) and not await db.scalar(
            select(referenced(asset_id))
        ):
            raise HTTPException(404, "Media not found")
        destination = path(row.id)
        if not destination.is_file():
            raise HTTPException(404, "Media not found")
        return FileResponse(
            destination,
            media_type=row.mime,
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )


@router.delete("/media/{asset_id}", status_code=204, dependencies=[Depends(same_origin)])
async def remove(asset_id: UUID, owner: Owner) -> None:
    async with sessions() as db, db.begin():
        row = await db.scalar(select(MediaAsset).where(MediaAsset.id == asset_id).with_for_update())
        if row is None or row.creator_id != owner.id:
            raise HTTPException(404, "Media not found")
        if await db.scalar(select(referenced(asset_id))):
            raise HTTPException(409, "Media attached to an invitation")
        await db.delete(row)
    path(asset_id).unlink(missing_ok=True)


@router.get("/admin/media", response_model=AdminMediaPage | list[AssetView])
async def admin_list(
    _: Admin,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[str, Query(max_length=100)] = "",
    kind: Kind | None = None,
    include_total: bool = False,
) -> AdminMediaPage | list[AssetView]:
    query = select(MediaAsset)
    if kind is not None:
        query = query.where(MediaAsset.kind == kind)
    term = search.strip()
    if term:
        query = query.where(
            or_(
                cast(MediaAsset.id, String).icontains(term, autoescape=True),
                cast(MediaAsset.creator_id, String).icontains(term, autoescape=True),
                MediaAsset.kind.icontains(term, autoescape=True),
                MediaAsset.mime.icontains(term, autoescape=True),
            )
        )
    async with sessions() as db:
        rows = await db.scalars(
            query.order_by(MediaAsset.created_at.desc(), MediaAsset.id.desc())
            .limit(limit)
            .offset(offset)
        )
        items = [view(row) for row in rows]
        if not include_total:
            return items
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        return AdminMediaPage(items=items, total=total)


@router.delete("/admin/media/{asset_id}", status_code=204, dependencies=[Depends(same_origin)])
async def admin_remove(asset_id: UUID, actor: Admin) -> None:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await db.scalar(select(MediaAsset).where(MediaAsset.id == asset_id).with_for_update())
        if row is None:
            raise HTTPException(404, "Media not found")
        record(db, actor, "media.deleted", str(asset_id))
        if await db.scalar(select(referenced(asset_id))):
            raise HTTPException(409, "Media attached to an invitation")
        await db.delete(row)
    path(asset_id).unlink(missing_ok=True)
