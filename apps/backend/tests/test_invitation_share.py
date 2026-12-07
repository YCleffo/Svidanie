from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image
from qrcode import QRCode
from qrcode.constants import ERROR_CORRECT_M

from app.invitations.telegram_share import qr_jpeg, share_article


def test_clickable_prepared_article() -> None:
    url = "https://lovrenta.example/invite/" + "a" * 43
    result = share_article(uuid4(), url, "date")
    content = result.input_message_content
    assert content is not None
    from aiogram.types import InputTextMessageContent, LinkPreviewOptions

    assert isinstance(content, InputTextMessageContent)
    assert content.parse_mode == "HTML"
    assert content.message_text.count(url) == 1
    assert f'<a href="{url}">Lovrenta</a>' in content.message_text
    custom = share_article(uuid4(), url, "date", "Brand & name", "<hello>").input_message_content
    assert isinstance(custom, InputTextMessageContent)
    assert custom.message_text == f'&lt;hello&gt;\n\n<a href="{url}">Brand &amp; name</a>'
    assert isinstance(content.link_preview_options, LinkPreviewOptions)
    assert content.link_preview_options.url == url
    assert content.link_preview_options.prefer_large_media is True


def test_qr_jpeg_preserves_every_module() -> None:
    url = "https://lovrenta.example/invite/" + "a" * 43
    qr = QRCode(error_correction=ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    modules = qr.get_matrix()
    with Image.open(BytesIO(qr_jpeg(url))) as image:
        assert image.format == "JPEG"
        assert image.width == image.height
        gray = image.convert("L")
        origin_x = (image.width - len(modules) * 10) // 2
        origin_y = origin_x + 12
        for y, row in enumerate(modules):
            for x, expected in enumerate(row):
                value = gray.getpixel((origin_x + x * 10 + 5, origin_y + y * 10 + 5))
                assert isinstance(value, int)
                assert (value < 128) == expected


@pytest.mark.anyio
async def test_browser_share_sends_only_to_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import AsyncMock, MagicMock

    from app.config import settings
    from app.identity.router import CreatorView
    from app.invitations.telegram_share import ShareMessage, send_chat_share

    invitation_id = uuid4()
    owner = CreatorView(id=uuid4(), display_name="Author", username=None)
    context = AsyncMock(return_value=("a" * 43, 123456, "date", "Lovrenta"))
    monkeypatch.setattr("app.invitations.telegram_share.share_context", context)
    monkeypatch.setattr(settings, "auth_origins", "https://lovrenta.example")
    monkeypatch.setattr(settings, "telegram_bot_username", "example_bot")
    bot = MagicMock()
    bot.send_message = AsyncMock()
    bot.__aenter__ = AsyncMock(return_value=bot)
    bot.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr("app.invitations.telegram_share.make_bot", lambda: bot)
    result = await send_chat_share(invitation_id, owner, ShareMessage(text="<Hello>"))
    context.assert_awaited_once_with(invitation_id, owner)
    assert result.bot_url == "https://t.me/example_bot"
    args = bot.send_message.await_args
    assert args is not None
    assert args.args[0] == 123456
    assert args.args[1] == (
        '&lt;Hello&gt;\n\n<a href="https://lovrenta.example/invite/' + "a" * 43 + '">Lovrenta</a>'
    )
    assert args.kwargs["parse_mode"] == "HTML"
