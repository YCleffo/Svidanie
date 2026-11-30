from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from aiogram import Bot
from aiogram.types import InlineQueryResultArticle, InputTextMessageContent
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.auth.router import same_origin, sessions
from app.config import settings
from app.identity.models import Creator
from app.identity.router import CreatorView, enabled, me
from app.invitations.models import Invitation

router = APIRouter(prefix="/api", tags=["telegram"])


class PreparedShare(BaseModel):
    id: str
    expiration_date: datetime


def share_origin() -> str:
    origins = settings.auth_origins.split(",")
    if len(origins) != 1:
        raise HTTPException(503, "Telegram sharing requires a canonical HTTPS origin")
    try:
        url = urlsplit(origins[0].strip())
        if (
            url.scheme == "https"
            and url.hostname
            and not url.username
            and not url.password
            and url.path in ("", "/")
            and not url.query
            and not url.fragment
        ):
            return f"https://{url.netloc}"
    except ValueError:
        pass
    raise HTTPException(503, "Telegram sharing requires a canonical HTTPS origin")


@router.post("/invitations/{invitation_id}/telegram-share", dependencies=[Depends(same_origin)])
async def prepare_share(
    invitation_id: UUID, owner: Annotated[CreatorView, Depends(me)]
) -> PreparedShare:
    if not enabled():
        raise HTTPException(503, "Telegram sharing unavailable")
    async with sessions() as db:
        row = await db.scalar(
            select(Invitation).where(
                Invitation.id == invitation_id,
                Invitation.creator_id == owner.id,
                Invitation.status == "published",
                Invitation.expires_at > datetime.now(UTC),
            )
        )
        creator = await db.get(Creator, owner.id)
        if not row or not row.token or not creator:
            raise HTTPException(404, "Invitation unavailable")
        token, telegram_id = row.token, creator.telegram_id
    origin = share_origin()
    result = InlineQueryResultArticle(
        id=str(invitation_id),
        title="Loventra",
        input_message_content=InputTextMessageContent(
            message_text=f"💌 Для тебя открытка!\n{origin}/invite/{token}"
        ),
    )
    try:
        async with Bot(settings.telegram_bot_token) as bot:
            prepared = await bot.save_prepared_inline_message(
                user_id=telegram_id,
                result=result,
                allow_user_chats=True,
                allow_group_chats=True,
                allow_channel_chats=True,
                allow_bot_chats=False,
                request_timeout=10,
            )
    except Exception:
        raise HTTPException(503, "Telegram sharing unavailable") from None
    expiration = prepared.expiration_date
    if isinstance(expiration, int):
        expiration = datetime.fromtimestamp(expiration, UTC)
    elif isinstance(expiration, timedelta):
        expiration = datetime.now(UTC) + expiration
    elif expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=UTC)
    return PreparedShare(id=prepared.id, expiration_date=expiration)
