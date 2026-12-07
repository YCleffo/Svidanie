import logging
from time import perf_counter
from uuid import uuid4

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("platform.http")


async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
    request_id = uuid4().hex
    request.state.request_id = request_id
    started = perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    if request.url.path.startswith(
        (
            "/api/admin/",
            "/api/legal/",
            "/api/auth/",
            "/api/identity/",
            "/api/community/",
            "/api/media",
            "/api/payments/",
            "/api/support/",
            "/api/invitations",
            "/api/public/invitations",
        )
    ):
        if "no-store" not in response.headers.get("Cache-Control", "").lower():
            response.headers["Cache-Control"] = "no-store"
    if request.url.path.startswith("/api/public/invitations"):
        response.headers["Referrer-Policy"] = "no-referrer"
    logger.info(
        "request_id=%s method=%s status=%d duration_ms=%.2f",
        request_id,
        request.method,
        response.status_code,
        (perf_counter() - started) * 1000,
    )
    return response
