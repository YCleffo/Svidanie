"""Verify expiry enforcement against an isolated synthetic payment stack."""

import json
import os
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

project = os.environ["IDENTITY_TEST_PROJECT"]
base = os.environ["E2E_BASE_URL"].rstrip("/")
assert project in {"svidanie-identity-test", "svidanie-ci"}
assert os.environ["PAYMENT_MODE"] == "mock"
assert os.environ["TELEGRAM_BOT_TOKEN"] == "synthetic-test-token"
assert urlsplit(base).hostname == "127.0.0.1"
config = json.load(urlopen(base + "/api/payments/config", timeout=5))
assert config["mode"] == "mock"
# Create and pay a dedicated fixture: independent of browser test order and shards.
fixture = """
import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from app.auth.router import sessions
from app.catalog.models import Template
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.contracts import InvitationCreate
from app.invitations.models import Invitation
from app.invitations.router import create
from app.payments.contracts import Checkout
from app.payments.models import Tariff
from app.payments.service import checkout, reconcile

async def main():
    assert (settings.payment_mode, settings.payment_test_guard, settings.telegram_bot_token) == (
        'mock', 'isolated-ci-only', 'synthetic-test-token')
    owner_id = uuid4()
    async with sessions() as db, db.begin():
        db.add(Creator(id=owner_id, telegram_id=int(owner_id.hex[:13], 16), display_name='Expiry fixture'))
        template = await db.get(Template, 'meeting')
        tariff = await db.get(Tariff, 1)
        assert template is not None and template.published_version is not None
        assert tariff is not None and tariff.enabled
        version, revision = template.published_version, tariff.revision
    owner = CreatorView(id=owner_id, display_name='Expiry fixture', username=None)
    draft = await create(InvitationCreate.model_validate({
        'template_id': 'meeting', 'template_version': version,
        'content': {'recipient': 'Fixture', 'message': 'Expiry fixture', 'theme': 'rose'},
    }), owner)
    order = await checkout(Checkout(invitation_id=draft.id, revision=draft.revision,
        tariff_revision=revision), owner.id, miniapp=False)
    assert (await reconcile(order.id, owner.id, simulated='succeeded')).status == 'succeeded'
    async with sessions() as db, db.begin():
        invitation = await db.get(Invitation, draft.id, with_for_update=True)
        assert invitation is not None and invitation.status == 'published' and invitation.token
        invitation.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        print(invitation.token)
    await engine.dispose()
asyncio.run(main())
"""
token = (
    subprocess.check_output(
        ["docker", "compose", "-p", project, "exec", "-T", "backend", "python", "-"],
        input=fixture,
        text=True,
    )
    .strip()
    .splitlines()[-1]
)
assert len(token) == 43
path = base + "/api/public/invitations/" + token
routes: tuple[tuple[str, str, dict[str, object] | None], ...] = (
    ("", "GET", None),
    ("/access", "GET", None),
    ("/media/00000000-0000-4000-8000-000000000001", "GET", None),
    ("/unlock", "POST", {"pin": "001234"}),
    ("/open", "POST", None),
    ("/reply", "POST", {"decision": "declined", "answers": {}}),
)
for route, method, data in routes:
    req = Request(
        path + route,
        method=method,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Origin": base, "Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=5) as response:
            raise AssertionError(f"{route or '/'}: unexpected {response.status}")
    except HTTPError as exc:
        assert exc.code == 410, (route, exc.code)
print("INVITATION_EXPIRY_SMOKE_PASS: 6 routes return 410")
