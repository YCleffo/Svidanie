"""Keep a production installation private until its public launch is approved."""

from fastapi import Request
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.config import settings
from app.core.installation import (
    public_setup_required,
    read_installation,
    telegram_config,
    telegram_context,
)

PUBLIC_SETUP_PATHS = frozenset(
    {
        "/api/installation",
        "/api/health",
        "/api/ready",
        "/api/auth/login",
        "/api/auth/me",
        "/api/auth/session",
        "/api/auth/logout",
        "/api/auth/change-password",
        "/api/branding",
    }
)


def setup_path_allowed(path: str, method: str) -> bool:
    if path.startswith("/api/admin/"):
        return True
    if path == "/api/branding":
        return method in ("GET", "HEAD")
    return path in PUBLIC_SETUP_PATHS


async def installation_gate(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if settings.deployment_mode != "production" or request.url.path in (
        "/api/health",
        "/api/ready",
    ):
        return await call_next(request)
    try:
        row = await read_installation()
    except SQLAlchemyError:
        return JSONResponse(
            {"detail": "Installation state unavailable"}, 503, headers={"Cache-Control": "no-store"}
        )
    if public_setup_required(row) and not setup_path_allowed(request.url.path, request.method):
        return JSONResponse(
            {"detail": "Installation required"},
            503,
            headers={"Cache-Control": "no-store", "X-Installation-Required": "true"},
        )
    context = telegram_context.set(telegram_config(row))
    try:
        return await call_next(request)
    finally:
        telegram_context.reset(context)
