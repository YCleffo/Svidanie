import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.admin.analytics import router as analytics_router
from app.admin.creators import router as creators_router
from app.admin.installation import router as installation_router
from app.admin.metrica import router as metrica_router
from app.admin.operations import router as operations_router
from app.admin.router import router as admin_router
from app.auth.router import router as auth_router
from app.auth.telegram_link import router as admin_telegram_router
from app.branding.executor import router as executor_router
from app.branding.router import router as branding_router
from app.catalog.router import router as catalog_router
from app.core.contracts import HealthResponse, ReadinessResponse
from app.core.http import request_context
from app.core.installation_gate import installation_gate
from app.core.worker_health import BACKEND, reset
from app.db import engine
from app.engagement import router as engagement_router
from app.homefaq import router as homefaq_router
from app.identity.privacy import router as privacy_router
from app.identity.retention import retention_loop
from app.identity.router import router as identity_router
from app.invitations.delivery import router as delivery_router
from app.invitations.meeting import router as meeting_router
from app.invitations.presets import router as preset_router
from app.invitations.reminders import router as reminder_router
from app.invitations.router import router as invitation_router
from app.invitations.telegram_share import router as telegram_share_router
from app.legal import router as legal_router
from app.media.cleanup import cleanup_loop
from app.media.router import router as media_router
from app.payments.credentials_router import router as payment_credentials_router
from app.payments.finance_router import router as finance_router
from app.payments.gifts import router as gifts_router
from app.payments.promos import router as promotions_router
from app.payments.router import router as payments_router
from app.payments.stars_receipts import receipt_loop
from app.payments.stars_refund import router as stars_refund_router
from app.payments.stars_router import router as stars_router
from app.payments.worker import payment_loop
from app.support import router as support_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    reset(BACKEND)
    tasks = [
        asyncio.create_task(cleanup_loop()),
        asyncio.create_task(payment_loop()),
        asyncio.create_task(receipt_loop()),
        asyncio.create_task(retention_loop()),
    ]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        await engine.dispose()


app = FastAPI(
    title="Platform API",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
app.middleware("http")(installation_gate)
app.middleware("http")(request_context)
app.include_router(installation_router)
app.include_router(auth_router)
app.include_router(admin_telegram_router)
app.include_router(branding_router)
app.include_router(executor_router)
app.include_router(admin_router)
app.include_router(analytics_router)
app.include_router(operations_router)
app.include_router(metrica_router)
app.include_router(creators_router)
app.include_router(identity_router)
app.include_router(privacy_router)
app.include_router(legal_router)
app.include_router(media_router)
app.include_router(catalog_router)
app.include_router(invitation_router)
app.include_router(meeting_router)
app.include_router(reminder_router)
app.include_router(preset_router)
app.include_router(delivery_router)
app.include_router(telegram_share_router)
app.include_router(payments_router)
app.include_router(promotions_router)
app.include_router(gifts_router)
app.include_router(payment_credentials_router)
app.include_router(stars_router)
app.include_router(stars_refund_router)
app.include_router(finance_router)
app.include_router(engagement_router)
app.include_router(homefaq_router)
app.include_router(support_router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    if request.url.path == "/api/admin/executor":
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {"loc": list(issue["loc"]), "msg": issue["msg"].removeprefix("Value error, ")}
                    for issue in exc.errors()
                ]
            },
            headers={"Cache-Control": "no-store"},
        )
    if request.url.path.startswith(
        (
            "/api/auth/",
            "/api/admin/",
            "/api/identity/",
            "/api/community/",
            "/api/payments/",
            "/api/support/",
            "/api/invitations",
            "/api/public/invitations/",
        )
    ):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request"},
            headers={"Cache-Control": "no-store"},
        )
    return await request_validation_exception_handler(request, exc)


@app.get("/api/health")
async def health() -> HealthResponse:
    return HealthResponse()


@app.get("/api/ready")
async def ready() -> ReadinessResponse:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return ReadinessResponse()
