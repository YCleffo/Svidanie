"""Contract, access and public endpoint checks for the home page FAQ."""

import uuid
from datetime import UTC, datetime

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import Select

from app import homefaq
from app.homefaq import HomeFaqInput, HomeFaqItem, HomeFaqView

NOW = datetime.now(UTC)


def row(
    question: str = "Вопрос", answer: str = "Ответ", position: int = 0, active: bool = True
) -> HomeFaqItem:
    return HomeFaqItem(
        id=uuid.uuid4(),
        question=question,
        answer=answer,
        position=position,
        active=active,
        created_at=NOW,
        updated_at=NOW,
    )


def test_faq_input_validation() -> None:
    valid = HomeFaqInput(question=" Вопрос ", answer=" Ответ ")
    assert valid.question == "Вопрос" and valid.answer == "Ответ"
    assert valid.position is None and valid.active is True
    assert HomeFaqInput(question="q", answer="a", position=5, active=False).active is False
    for payload in (
        {"question": "", "answer": "a"},
        {"question": "   ", "answer": "a"},
        {"question": "q", "answer": ""},
        {"question": "q", "answer": "  "},
        {"question": "q" * 201, "answer": "a"},
        {"question": "q", "answer": "a" * 4001},
        {"question": "q", "answer": "a", "position": -1},
        {"question": "q", "answer": "a", "position": 1001},
    ):
        with pytest.raises(ValidationError):
            HomeFaqInput.model_validate(payload)


def test_faq_view_reads_model_attributes() -> None:
    view = HomeFaqView.model_validate(row())
    assert view.question == "Вопрос" and view.active is True
    assert view.created_at == NOW and view.updated_at == NOW


class FakeSession:
    def __init__(self, rows: list[HomeFaqItem]) -> None:
        self._rows = rows
        self.queries: list[Select[tuple[HomeFaqItem]]] = []

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False

    async def scalars(self, query: Select[tuple[HomeFaqItem]]) -> list[HomeFaqItem]:
        self.queries.append(query)
        return list(self._rows)


@pytest.mark.anyio
async def test_public_endpoint_returns_active_items_in_order(
    monkeypatch: pytest.MonkeyPatch, asgi_client: httpx.AsyncClient
) -> None:
    fake = FakeSession([row("Первый", position=0), row("Второй", position=1)])
    monkeypatch.setattr(homefaq, "sessions", lambda: fake)
    response = await asgi_client.get("/api/home-faq")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert [item["question"] for item in response.json()["items"]] == ["Первый", "Второй"]
    sql = str(fake.queries[0].compile(compile_kwargs={"literal_binds": True}))
    assert "home_faq_items.active" in sql
    assert "ORDER BY home_faq_items.position, home_faq_items.id" in sql


@pytest.mark.anyio
async def test_public_endpoint_without_items(
    monkeypatch: pytest.MonkeyPatch, asgi_client: httpx.AsyncClient
) -> None:
    monkeypatch.setattr(homefaq, "sessions", lambda: FakeSession([]))
    response = await asgi_client.get("/api/home-faq")
    assert response.status_code == 200
    assert response.json() == {"items": []}


@pytest.mark.anyio
async def test_admin_endpoints_require_session_and_origin(
    asgi_client: httpx.AsyncClient,
) -> None:
    assert (await asgi_client.get("/api/admin/home-faq")).status_code == 401
    assert (
        await asgi_client.post(
            "/api/admin/home-faq",
            json={"question": "q", "answer": "a"},
            headers={"Origin": "http://localhost:8077"},
        )
    ).status_code == 401
    item_url = "/api/admin/home-faq/" + str(uuid.uuid4())
    same_origin = {"Origin": "http://localhost:8077"}
    foreign = {"Origin": "https://foreign.invalid"}
    assert (
        await asgi_client.put(item_url, json={"question": "q", "answer": "a"}, headers=foreign)
    ).status_code == 403
    assert (await asgi_client.request("DELETE", item_url, headers=foreign)).status_code == 403
    assert (
        await asgi_client.put(item_url, json={"question": "q", "answer": "a"}, headers=same_origin)
    ).status_code == 401
    assert (await asgi_client.request("DELETE", item_url, headers=same_origin)).status_code == 401
