import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError

import app.main as main
from app.config import Settings


@pytest.mark.anyio
async def test_health(asgi_client: httpx.AsyncClient) -> None:
    response = await asgi_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "backend"}


@pytest.mark.anyio
async def test_readiness_unavailable(
    asgi_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class UnavailableEngine:
        def connect(self) -> None:
            raise SQLAlchemyError("test database unavailable")

    monkeypatch.setattr(main, "engine", UnavailableEngine())
    response = await asgi_client.get("/api/ready")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


def test_database_url_preserves_special_characters() -> None:
    settings = Settings(
        postgres_host="postgres",
        postgres_db="test_db",
        postgres_user="test_user",
        postgres_password="p@ss:/?#",
    )
    url = settings.database_url
    assert url.drivername == "postgresql+psycopg"
    assert url.password == "p@ss:/?#"
    assert url.host == "postgres"
    assert url.database == "test_db"


@pytest.mark.anyio
async def test_openapi_routes(asgi_client: httpx.AsyncClient) -> None:
    response = await asgi_client.get("/api/openapi.json")
    assert response.status_code == 200
    assert set(response.json()["paths"]) == {
        "/api/health",
        "/api/ready",
        "/api/installation",
        "/api/admin/installation",
        "/api/admin/installation/telegram",
        "/api/admin/installation/complete",
        "/api/admin/installation/public-preview",
        "/api/reviews",
        "/api/community/me",
        "/api/community/review",
        "/api/community/partner",
        "/api/community/referral",
        "/api/admin/community",
        "/api/admin/community/{kind}/{item_id}",
        "/api/auth/login",
        "/api/auth/me",
        "/api/auth/session",
        "/api/auth/logout",
        "/api/auth/change-password",
        "/api/auth/telegram",
        "/api/auth/telegram/challenge",
        "/api/auth/telegram/confirm",
        "/api/auth/telegram/cancel",
        "/api/auth/telegram/unlink",
        "/api/branding",
        "/api/admin/branding",
        "/api/admin/executor",
        "/api/admin/overview",
        "/api/admin/analytics",
        "/api/admin/finance/events",
        "/api/admin/finance/orders/{order_id}/refund",
        "/api/admin/finance/orders/{order_id}/reconcile",
        "/api/admin/creators",
        "/api/admin/creators/{creator_id}/revoke-sessions",
        "/api/admin/creators/revoke-sessions",
        "/api/admin/accounts",
        "/api/admin/accounts/{account_id}",
        "/api/admin/accounts/{account_id}/reset-password",
        "/api/admin/audit",
        "/api/identity/status",
        "/api/identity/miniapp",
        "/api/identity/challenge",
        "/api/identity/poll",
        "/api/identity/me",
        "/api/identity/review-login",
        "/api/identity/account",
        "/api/identity/logout",
        "/api/identity/notifications",
        "/api/media/{kind}",
        "/api/media",
        "/api/media/{asset_id}/content",
        "/api/media/{asset_id}",
        "/api/admin/media",
        "/api/admin/media/{asset_id}",
        "/api/catalog",
        "/api/invitations",
        "/api/invitations/creation/{request_id}",
        "/api/invitations/{invitation_id}/duplicate",
        "/api/invitations/{invitation_id}/delivery",
        "/api/invitations/{invitation_id}/meeting",
        "/api/invitations/{invitation_id}/reminder",
        "/api/identity/presets",
        "/api/identity/presets/{preset_id}",
        "/api/public/invitations/{token}/meeting",
        "/api/payments/config",
        "/api/payments/stars/config",
        "/api/admin/payments/stars/tariffs",
        "/api/admin/payments/stars/tariffs/{product}",
        "/api/admin/operations/queues",
        "/api/admin/operations/receipts/{receipt_id}/retry",
        "/api/admin/finance/orders/{order_id}/stars-refund",
        "/api/payments/checkout",
        "/api/payments/quote",
        "/api/payments/gifts",
        "/api/admin/payments/premium",
        "/api/admin/finance/orders/{order_id}/recover",
        "/api/payments/gifts/checkout",
        "/api/payments/gifts/{order_id}/code",
        "/api/payments/gifts/redeem",
        "/api/admin/promotions",
        "/api/admin/promotions/{code}",
        "/api/payments/orders",
        "/api/payments/orders/{order_id}/refresh",
        "/api/payments/orders/{order_id}/mock",
        "/api/payments/webhook",
        "/api/admin/payments",
        "/api/admin/payments/credentials",
        "/api/admin/payments/credentials/{mode}",
        "/api/admin/payments/tariff",
        "/api/admin/payments/addons/{product}",
        "/api/admin/payments/{order_id}/refresh",
        "/api/invitations/{invitation_id}",
        "/api/invitations/{invitation_id}/revoke",
        "/api/invitations/{invitation_id}/telegram-share",
        "/api/invitations/{invitation_id}/telegram-share/chat",
        "/api/admin/support/tickets/{ticket_id}/attachments/{attachment_id}",
        "/api/admin/support/tickets/{ticket_id}/assignment",
        "/api/admin/support/tickets/{ticket_id}/status",
        "/api/admin/support/tickets/{ticket_id}/messages",
        "/api/admin/support/tickets/{ticket_id}",
        "/api/admin/support/tickets",
        "/api/support/tickets/{ticket_id}/attachments/{attachment_id}",
        "/api/support/tickets/{ticket_id}/status",
        "/api/support/tickets/{ticket_id}/messages",
        "/api/support/tickets/{ticket_id}",
        "/api/support/tickets",
        "/api/admin/metrica/report/{kind}",
        "/api/admin/metrica/counter",
        "/api/admin/metrica/counters",
        "/api/admin/metrica/disconnect",
        "/api/admin/metrica/exchange",
        "/api/admin/metrica/connect",
        "/api/admin/metrica/status",
        "/api/admin/metrica/oauth",
        "/api/admin/legal/{slug}/{revision_id}/publish",
        "/api/admin/legal/{slug}/preview",
        "/api/admin/legal/{slug}/template",
        "/api/admin/legal-variables",
        "/api/admin/legal-variables/{token}",
        "/api/admin/legal/refresh-all",
        "/api/admin/legal-html",
        "/api/admin/legal/{slug}",
        "/api/legal/{slug}",
        "/api/legal/{slug}/revisions/{revision_id}",
        "/api/public/invitations/{token}/share-qr.jpg",
        "/api/public/invitations/{token}/share-preview",
        "/api/public/invitations/{token}",
        "/api/public/invitations/{token}/access",
        "/api/public/invitations/{token}/unlock",
        "/api/public/invitations/{token}/open",
        "/api/public/invitations/{token}/reply",
        "/api/public/invitations/{token}/media/{asset_id}",
        "/api/admin/invitations",
        "/api/admin/invitations/{invitation_id}/revoke",
        "/api/admin/catalog",
        "/api/admin/catalog/categories",
        "/api/admin/catalog/categories/{category_id}",
        "/api/admin/catalog/templates",
        "/api/admin/catalog/templates/{template_id}",
        "/api/admin/catalog/templates/{template_id}/publish",
        "/api/admin/catalog/templates/{template_id}/unpublish",
        "/api/admin/catalog/templates/{template_id}/versions",
        "/api/home-faq",
        "/api/admin/home-faq",
        "/api/admin/home-faq/{item_id}",
    }


@pytest.mark.anyio
async def test_request_ids_are_unique(asgi_client: httpx.AsyncClient) -> None:
    first = await asgi_client.get("/api/health")
    second = await asgi_client.get("/api/health")
    assert len(first.headers["X-Request-ID"]) == 32
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]
