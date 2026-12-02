from io import BytesIO
from uuid import uuid4

from PIL import Image
from qrcode import QRCode
from qrcode.constants import ERROR_CORRECT_M

from app.invitations.telegram_share import qr_jpeg, share_article


def test_clickable_prepared_article() -> None:
    url = "https://loventra.example/invite/" + "a" * 43
    result = share_article(uuid4(), url, "date")
    content = result.input_message_content
    assert content is not None
    from aiogram.types import InputTextMessageContent, LinkPreviewOptions

    assert isinstance(content, InputTextMessageContent)
    assert content.parse_mode == "HTML"
    assert content.message_text.count(url) == 1
    assert f'<a href="{url}">Тык сюда' in content.message_text
    assert isinstance(content.link_preview_options, LinkPreviewOptions)
    assert content.link_preview_options.url == url
    assert content.link_preview_options.prefer_large_media is True


def test_qr_jpeg_preserves_every_module() -> None:
    url = "https://loventra.example/invite/" + "a" * 43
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
