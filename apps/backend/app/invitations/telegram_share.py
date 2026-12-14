# ruff: noqa: RUF001 -- Russian invitation copy.
from datetime import UTC, datetime, timedelta
from html import escape
from io import BytesIO
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from aiogram.types import (
    InlineQueryResultArticle,
    InlineQueryResultPhoto,
    InputTextMessageContent,
    LinkPreviewOptions,
)
from anyio import to_thread
from fastapi import APIRouter, Depends, HTTPException, Path, Response
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field
from qrcode import QRCode
from qrcode.constants import ERROR_CORRECT_M
from qrcode.image.pil import PilImage
from sqlalchemy import Select, select

from app.auth.router import same_origin, sessions
from app.branding.models import Branding
from app.config import settings
from app.core.installation import telegram_settings
from app.core.telegram import make_bot
from app.identity.models import Creator
from app.identity.router import CreatorView, enabled, me
from app.invitations.access import waiting
from app.invitations.models import Invitation

router = APIRouter(prefix="/api", tags=["telegram"])
Token = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{43}$")]
Kind = Literal["date", "birthday", "spring", "winter", "defender", "valentine", "surprise"]


class PreparedShare(BaseModel):
    id: str
    expiration_date: datetime


class ShareMessage(BaseModel):
    text: str | None = Field(default=None, max_length=1000)


class ChatShare(BaseModel):
    bot_url: str


class SharePreview(BaseModel):
    kind: Kind


def preview_kind(row: Invitation) -> Kind:
    # A locked/scheduled card keeps even its occasion a surprise.
    if row.pin_hash or waiting(row, datetime.now(UTC)):
        return "surprise"
    category = row.snapshot.get("category_id")
    if category == "meeting":
        return "date"
    if category == "birthday":
        return "birthday"
    if category == "spring":
        return "spring"
    if category == "february-23":
        return "defender"
    if category == "valentine":
        return "valentine"
    if category == "new-year":
        return "winter"
    return "surprise"


def share_copy(kind: Kind) -> tuple[str, str]:
    return {
        "date": ("У меня к тебе предложение 💌", "Тык сюда — там кое-что для тебя"),
        "birthday": ("Для тебя маленький праздничный сюрприз 🎁", "Тык сюда — открывай!"),
        "spring": ("Для тебя немного весны 🌷", "Тык сюда — открывай!"),
        "defender": ("Для тебя праздничный сюрприз ⭐", "Тык сюда — открывай!"),
        "valentine": ("Для тебя маленькая валентинка 💌", "Тык сюда — открывай!"),
        "winter": ("Для тебя немного новогоднего волшебства ✨", "Тык сюда — открывай!"),
        "surprise": ("Псс… тут кое-что для тебя 💌", "Тык сюда — это тебе!"),
    }[kind]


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


def live_invitation() -> Select[Invitation]:
    return select(Invitation).where(
        Invitation.status == "published",
        Invitation.expires_at > datetime.now(UTC),
    )


@router.get("/public/invitations/{token}/share-preview", response_model=SharePreview)
async def share_preview(token: Token, response: Response) -> SharePreview:
    # No access endpoint, timer start, open event, PIN checks, or user content.
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    async with sessions() as db:
        row = await db.scalar(live_invitation().where(Invitation.token == token))
        if row is None:
            raise HTTPException(404, "Invitation unavailable")
        return SharePreview(kind=preview_kind(row))


def qr_jpeg(url: str, brand_name: str = "Lovrenta") -> bytes:
    qr = QRCode(error_correction=ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    code = (
        qr.make_image(image_factory=PilImage, fill_color="#30232b", back_color="white")
        .get_image()
        .convert("RGB")
    )
    # A branded square with an unaltered high-contrast QR and four-module quiet zone.
    width = max(680, code.width + 144)
    image = Image.new("RGB", (width, width), "#f9eef2")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((24, 24, width - 25, width - 25), radius=38, fill="#ffffff")
    image.paste(code, ((width - code.width) // 2, (width - code.height) // 2 + 12))
    font_size = 30
    font = ImageFont.load_default(size=font_size)
    while font.getlength(brand_name) > width - 80 and font_size > 10:
        font_size -= 2
        font = ImageFont.load_default(size=font_size)
    draw.text((width / 2, 55), brand_name, fill="#a8295e", font=font, anchor="mm")
    draw.text(
        (width / 2, width - 49),
        "SCAN ME",
        fill="#30232b",
        font=ImageFont.load_default(size=17),
        anchor="mm",
    )
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=96, subsampling=0)
    return stream.getvalue()


@router.get("/public/invitations/{token}/share-qr.jpg")
async def share_qr(token: Token) -> Response:
    async with sessions() as db:
        exists = await db.scalar(
            live_invitation().with_only_columns(Invitation.id).where(Invitation.token == token)
        )
        branding = await db.get(Branding, 1)
        brand_name = (branding.name or "").strip() if branding else ""
    if exists is None:
        raise HTTPException(404, "Invitation unavailable")
    url = share_origin() + "/invite/" + token
    content = await to_thread.run_sync(qr_jpeg, url, brand_name or "Lovrenta")
    return Response(
        content,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
            "X-Content-Type-Options": "nosniff",
        },
    )


def share_article(
    invitation_id: UUID,
    url: str,
    kind: Kind,
    brand_name: str = "Lovrenta",
    text: str | None = None,
) -> InlineQueryResultArticle:
    lead = share_copy(kind)[0] if text is None else text.strip()
    link = f'<a href="{escape(url, quote=True)}">{escape(brand_name)}</a>'
    message = f"{escape(lead)}\n\n{link}" if lead else link
    return InlineQueryResultArticle(
        id=str(invitation_id),
        title=brand_name,
        description=lead,
        input_message_content=InputTextMessageContent(
            message_text=message,
            parse_mode="HTML",
            link_preview_options=LinkPreviewOptions(
                url=url, prefer_large_media=True, show_above_text=False
            ),
        ),
    )


async def share_context(invitation_id: UUID, owner: CreatorView) -> tuple[str, int, Kind, str]:
    if not enabled():
        raise HTTPException(503, "Telegram sharing unavailable")
    async with sessions() as db:
        row = await db.scalar(
            live_invitation().where(
                Invitation.id == invitation_id,
                Invitation.creator_id == owner.id,
            )
        )
        creator = await db.get(Creator, owner.id)
        if not row or not row.token or not creator:
            raise HTTPException(404, "Invitation unavailable")
        if creator.telegram_id is None:
            raise HTTPException(409, "Telegram account required")
        token, telegram_id, kind = row.token, creator.telegram_id, preview_kind(row)
        branding = await db.get(Branding, 1)
        brand_name = ((branding.name or "").strip() if branding else "") or "Lovrenta"
    return token, telegram_id, kind, brand_name


@router.post(
    "/invitations/{invitation_id}/telegram-share/chat", dependencies=[Depends(same_origin)]
)
async def send_chat_share(
    invitation_id: UUID,
    owner: Annotated[CreatorView, Depends(me)],
    payload: ShareMessage,
) -> ChatShare:
    token, telegram_id, kind, brand_name = await share_context(invitation_id, owner)
    url = share_origin() + "/invite/" + token
    content = share_article(
        invitation_id, url, kind, brand_name, payload.text
    ).input_message_content
    assert isinstance(content, InputTextMessageContent)
    try:
        async with make_bot() as bot:
            await bot.send_message(
                telegram_id,
                content.message_text,
                parse_mode=content.parse_mode,
                link_preview_options=content.link_preview_options,
                request_timeout=10,
            )
    except Exception:
        raise HTTPException(503, "Telegram sharing unavailable") from None
    return ChatShare(bot_url=f"https://t.me/{telegram_settings().telegram_bot_username}")


@router.post("/invitations/{invitation_id}/telegram-share", dependencies=[Depends(same_origin)])
async def prepare_share(
    invitation_id: UUID,
    owner: Annotated[CreatorView, Depends(me)],
    format: Literal["link", "qr"] = "link",
    payload: ShareMessage | None = None,
) -> PreparedShare:
    token, telegram_id, kind, brand_name = await share_context(invitation_id, owner)
    origin = share_origin()
    url = origin + "/invite/" + token
    if format == "qr":
        photo_url = origin + "/api/public/invitations/" + token + "/share-qr.jpg"
        lead, cta = share_copy(kind)
        result = InlineQueryResultPhoto(
            id=str(invitation_id) + "-qr",
            photo_url=photo_url,
            thumbnail_url=photo_url,
            title=f"{brand_name} · QR",
            caption=f'{escape(lead)}\n<a href="{escape(url, quote=True)}">{escape(cta)}</a>',
            parse_mode="HTML",
        )
    else:
        result = share_article(
            invitation_id, url, kind, brand_name, payload.text if payload else None
        )
    try:
        async with make_bot() as bot:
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
