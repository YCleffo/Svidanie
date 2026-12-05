"""Support acceptance on a disposable migrated database."""

import asyncio
import base64
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import func, select

from app.admin.models import AuditEvent
from app.auth.bootstrap import create
from app.auth.router import sessions
from app.auth.security import new_token, token_digest
from app.config import settings
from app.db import engine
from app.identity.models import Creator, CreatorSession
from app.identity.telegram_notifications import TelegramNotification
from app.main import app
from app.support import SupportAttachment, SupportMessage, SupportTicket


async def seed_creator(telegram_id: int) -> str:
    token = new_token()
    async with sessions() as db, db.begin():
        creator = Creator(
            telegram_id=telegram_id, display_name=f"Test {telegram_id}", username=None
        )
        db.add(creator)
        await db.flush()
        db.add(
            CreatorSession(
                token_hash=token_digest(token),
                creator_id=creator.id,
                expires_at=datetime.now(UTC) + timedelta(days=1),
            )
        )
    return token


async def main() -> None:
    assert settings.postgres_db.startswith("lovrenta_r9_test_"), "Use a disposable database"
    await create("support-test-admin", "test-only-support-password")
    await create("support-other-admin", "test-only-support-password")
    first = await seed_creator(900001)
    second = await seed_creator(900002)
    transport = httpx.ASGITransport(app=app)
    headers = {"Origin": "http://test"}
    async with (
        httpx.AsyncClient(
            transport=transport, base_url="http://test", cookies={"creator_session": first}
        ) as owner,
        httpx.AsyncClient(
            transport=transport, base_url="http://test", cookies={"creator_session": second}
        ) as other,
        httpx.AsyncClient(transport=transport, base_url="http://test") as admin,
        httpx.AsyncClient(transport=transport, base_url="http://test") as operator2,
        httpx.AsyncClient(transport=transport, base_url="http://test") as anonymous,
    ):
        path = "/api/support/tickets"
        staff = "/api/admin/support/tickets"
        assert (await anonymous.get(path)).status_code == 401
        assert (await owner.get(staff)).status_code == 401
        assert (
            await admin.post(
                "/api/auth/login",
                json={"login": "support-test-admin", "password": "test-only-support-password"},
                headers=headers,
            )
        ).status_code == 200
        assert (
            await operator2.post(
                "/api/auth/login",
                json={"login": "support-other-admin", "password": "test-only-support-password"},
                headers=headers,
            )
        ).status_code == 200
        payload = {
            "request_id": str(uuid4()),
            "subject": "Test payment",
            "category": "payment",
            "body": "Hello",
            "attachments": [
                {
                    "name": "receipt.txt",
                    "mime": "text/plain",
                    "data": base64.b64encode(b"Private receipt").decode(),
                }
            ],
        }
        assert (await owner.post(path, json=payload)).status_code == 403
        created = await owner.post(path, json=payload, headers=headers)
        assert created.status_code == 201, created.text
        ticket = created.json()["ticket"]["id"]
        attachment = created.json()["messages"][0]["attachments"][0]["id"]
        repeat = await owner.post(path, json=payload, headers=headers)
        assert repeat.status_code == 201 and repeat.json()["ticket"]["id"] == ticket
        assert len((await owner.get(path)).json()) == 1
        assert (await other.get(path)).json() == []
        assert (await other.get(f"{path}/{ticket}")).status_code == 404
        assert (
            await other.post(
                f"{path}/{ticket}/messages",
                json={"request_id": str(uuid4()), "body": "intrusion"},
                headers=headers,
            )
        ).status_code == 404
        download_path = f"{path}/{ticket}/attachments/{attachment}"
        assert (await other.get(download_path)).status_code == 404
        assert (await anonymous.get(download_path)).status_code == 401
        downloaded = await owner.get(download_path)
        assert downloaded.content == b"Private receipt"
        assert downloaded.headers["content-type"] == "application/octet-stream"
        assert downloaded.headers["cache-control"] == "private, no-store"
        assert "attachment;" in downloaded.headers["content-disposition"]
        assert (
            await admin.get(f"{staff}/{ticket}/attachments/{attachment}")
        ).content == b"Private receipt"
        queue = await admin.get(
            staff,
            params={
                "status": "waiting_operator",
                "category": "payment",
                "search": "payment",
                "assigned": "unassigned",
                "include_total": "true",
            },
        )
        assert queue.status_code == 200 and queue.json()["total"] == 1, queue.text
        assert len(queue.json()["items"]) == 1, queue.text
        assert (
            await admin.put(
                f"{staff}/{ticket}/assignment", json={"assigned": True}, headers=headers
            )
        ).status_code == 200
        assert (
            await operator2.put(
                f"{staff}/{ticket}/assignment", json={"assigned": True}, headers=headers
            )
        ).status_code == 409
        mine = (await admin.get(staff, params={"assigned": "mine", "include_total": "true"})).json()
        assert mine["total"] == 1 and len(mine["items"]) == 1
        assert (await admin.get(staff, params={"assigned": "mine"})).json() == mine["items"]
        assert (
            await admin.get(
                staff, params={"assigned": "mine", "offset": 1, "include_total": "true"}
            )
        ).json() == {"items": [], "total": 1}
        message = {"request_id": str(uuid4()), "body": "Operator reply"}
        answer = await admin.post(f"{staff}/{ticket}/messages", json=message, headers=headers)
        assert answer.status_code == 200, answer.text
        assert answer.json()["ticket"]["status"] == "waiting_user"
        assert (
            len(
                (
                    await admin.post(f"{staff}/{ticket}/messages", json=message, headers=headers)
                ).json()["messages"]
            )
            == 2
        )
        reply = await owner.post(
            f"{path}/{ticket}/messages",
            json={"request_id": str(uuid4()), "body": "Thank you"},
            headers=headers,
        )
        assert (
            reply.status_code == 200 and reply.json()["ticket"]["status"] == "waiting_operator"
        ), reply.text
        bad_file = {
            "request_id": str(uuid4()),
            "body": "",
            "attachments": [{"name": "fake.pdf", "mime": "application/pdf", "data": "dGVzdA=="}],
        }
        assert (
            await owner.post(f"{path}/{ticket}/messages", json=bad_file, headers=headers)
        ).status_code == 422
        assert (
            await owner.put(
                f"{path}/{ticket}/status", json={"status": "waiting_user"}, headers=headers
            )
        ).status_code == 422
        closed = await admin.put(
            f"{staff}/{ticket}/status", json={"status": "closed"}, headers=headers
        )
        assert closed.status_code == 200 and closed.json()["ticket"]["status"] == "closed"
        assert (
            await owner.post(
                f"{path}/{ticket}/messages",
                json={"request_id": str(uuid4()), "body": "closed"},
                headers=headers,
            )
        ).status_code == 409
        reopened = await owner.put(
            f"{path}/{ticket}/status", json={"status": "waiting_operator"}, headers=headers
        )
        assert reopened.status_code == 200, reopened.text
        assert len(reopened.json()["messages"]) == 3
        async with sessions() as db:
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(TelegramNotification)
                    .where(TelegramNotification.kind == "support_reply")
                )
            ) == 1
        assert (
            await owner.request(
                "DELETE", "/api/identity/account", json={"confirm": "DELETE"}, headers=headers
            )
        ).status_code == 204
        assert (await admin.get(f"{staff}/{ticket}")).status_code == 404
        async with sessions() as db:
            for model in (SupportTicket, SupportMessage, SupportAttachment):
                assert (await db.scalar(select(func.count()).select_from(model))) == 0
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(AuditEvent)
                    .where(AuditEvent.action == "support.reply")
                )
            ) == 1
    await engine.dispose()
    print(
        "R9_SMOKE_PASS: create, idempotency, owner ACL, private files, assignments, replies, status, audit, cascade deletion"
    )


if __name__ == "__main__":
    asyncio.run(main())
