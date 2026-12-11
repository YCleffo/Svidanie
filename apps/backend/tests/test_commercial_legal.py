from datetime import UTC, datetime

import pytest
from aiogram.client.session.aiohttp import AiohttpSession
from pydantic import ValidationError

from app.branding.executor import (
    Executor,
    LegalType,
    check_digit,
    registration_errors,
    required_fields,
)
from app.config import Settings
from app.core.telegram import make_bot
from app.legal import (
    REGISTRY,
    TEMPLATE_TITLES,
    LegalInput,
    LegalRevision,
    commercial_template,
    published_content,
    render_document,
)


@pytest.mark.parametrize(
    ("kind", "inn", "ogrn_prefix", "kpp"),
    [
        ("ip", "500100732259", "32477000000001", None),
        ("company", "7707083893", "124770000001", "7701AZ001"),
        ("self_employed", "500100732259", None, None),
    ],
)
def test_registration(kind: LegalType, inn: str, ogrn_prefix: str | None, kpp: str | None) -> None:
    ogrn = (
        ogrn_prefix + str(int(ogrn_prefix) % (13 if kind == "ip" else 11) % 10)
        if ogrn_prefix
        else None
    )
    validated = Executor(legal_type=kind, inn=inn, ogrn=ogrn, kpp=kpp)
    assert not registration_errors(validated)
    assert ("ogrn" in required_fields(kind)) == bool(ogrn)
    assert ("kpp" in required_fields(kind)) == bool(kpp)
    bad_inn = inn[:-1] + str((int(inn[-1]) + 1) % 10)
    assert "inn" in registration_errors(validated.model_copy(update={"inn": bad_inn}))
    if ogrn:
        bad_ogrn = ogrn[:-1] + str((int(ogrn[-1]) + 1) % 10)
        assert "ogrn" in registration_errors(validated.model_copy(update={"ogrn": bad_ogrn}))
    assert "kpp" in registration_errors(validated.model_copy(update={"kpp": "0123.4001"}))
    assert check_digit("12", (2,)) == 2


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "a..b@example.test"),
        ("email", "a@-example.test"),
        ("phone", "1234"),
        ("phone", "+1(222 333 44444"),
        ("website", "http://example.test"),
        ("website", "https://u:p@example.test"),
        ("website", "https://example.test:99999"),
        ("support_telegram", "https://t.me/fixture"),
    ],
)
def test_contact_validation(field: str, value: str) -> None:
    with pytest.raises(ValidationError) as error:
        Executor.model_validate({field: value})
    assert error.value.errors()[0]["loc"] == (field,)


def test_each_variable_is_escaped_without_resolving_nested_values() -> None:
    body = "".join(f"<p>[[{key}]]</p>" for key in REGISTRY)
    body += '<p>[[unknown]]</p><a href="/offer?q=[[brand]]">Link</a><script>drop</script>'
    assert len(REGISTRY) == 17
    now = datetime.now(UTC).date()
    payload = LegalInput(title="[[brand]]", notice="[[inn]]", body=body, effective_on=now)
    unsafe = '<img src=x onerror="bad">[[email]] &'
    values = {key: unsafe + key for key in REGISTRY}
    result, snapshot = render_document(payload, values, ["phone"])
    assert snapshot == values
    assert result.document.title == unsafe + "brand"
    assert result.document.notice == unsafe + "inn"
    assert result.unknown == ["unknown"]
    assert result.invalid_links == ["brand"]
    assert result.missing == ["phone"]
    assert "<img" not in result.document.body and "<script" not in result.document.body
    for key in REGISTRY:
        assert f'&lt;img src=x onerror="bad"&gt;[[email]] &amp;{key}</p>' in result.document.body


def test_historical_rendering_does_not_infer_old_terms() -> None:
    now = datetime.now(UTC)
    item = LegalRevision(
        slug="offer",
        title="[[brand]]",
        notice="",
        body="<p>[[tariff]]</p>",
        effective_on=now.date(),
        published_at=now,
    )
    first = published_content(item)
    assert first.legacy and first.body != item.body
    item.published_title = "Frozen title"
    item.published_html = "<p>Frozen terms</p>"
    item.variable_snapshot = {}
    assert published_content(item).body == item.published_html
    assert published_content(item).title == item.published_title
    assert not published_content(item).legacy


def test_preview_rejects_tokens_split_by_inline_formatting() -> None:
    now = datetime.now(UTC).date()
    payload = LegalInput(
        title="Fixture",
        body="<p>[[br<strong>and</strong>]]</p><p>[[not_<em>known</em>]]</p><p>[[brand]]</p>",
        effective_on=now,
    )
    result, _ = render_document(payload, {"brand": "Resolved"}, [])
    assert result.split_tokens == ["brand", "not_known"]
    assert result.unknown == ["not_known"]
    assert "<p>Resolved</p>" in result.document.body


@pytest.mark.anyio
async def test_commercial_templates_use_known_variables() -> None:
    from uuid import uuid4

    from app.auth.contracts import AccountView

    actor = AccountView(id=uuid4(), login="fixture", role="admin")
    values = dict.fromkeys(REGISTRY, "Fixture")
    for slug in TEMPLATE_TITLES:
        payload = await commercial_template(slug, actor)
        result, snapshot = render_document(payload, values, [])
        assert not result.unknown and not result.invalid_links
        assert {"legal_name", "inn", "legal_address", "email", "website"} <= snapshot.keys()
        assert "[[" not in result.document.body
        assert "Проект документа" not in result.document.body


@pytest.mark.anyio
async def test_shared_telegram_factory_accepts_http_proxy_and_direct_connection() -> None:
    from pydantic import SecretStr

    direct = Settings(telegram_bot_token="123456:fixture")
    async with make_bot(direct) as bot:
        assert bot.id == 123456 and isinstance(bot.session, AiohttpSession)
        assert bot.session.proxy is None
    proxy = direct.model_copy(update={"telegram_proxy_url": SecretStr("http://proxy.invalid:3128")})
    async with make_bot(proxy, token="987654:fixture") as bot:
        assert bot.id == 987654 and isinstance(bot.session, AiohttpSession)
        assert bot.session.proxy == "http://proxy.invalid:3128"
