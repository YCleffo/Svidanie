"""Read-only Yandex Metrica reports and session-bound OAuth."""

import asyncio
import base64
import hashlib
import secrets
from collections import OrderedDict
from datetime import UTC, date, datetime, timedelta
from time import monotonic
from typing import Annotated, cast
from urllib.parse import urlencode, urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    SecretStr,
    StringConstraints,
    ValidationError,
)
from sqlalchemy import DateTime, Integer, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.admin.audit import record
from app.admin.installation import reauthenticate, verify_account
from app.admin.router import Actor, verify_actor
from app.auth.router import COOKIE, same_origin, sessions
from app.auth.security import token_digest
from app.config import settings
from app.db import Base

router = APIRouter(prefix="/api/admin/metrica", tags=["metrica"])
API = "https://api-metrika.yandex.net"
OAUTH = "https://oauth.yandex.ru"
REDIRECT_URI = OAUTH + "/verification_code"
TOKEN_URL = OAUTH + "/token"
TOKEN_ERRORS = {
    "invalid_client": "Yandex rejected the OAuth application credentials",
    "unauthorized_client": "Yandex rejected the OAuth application credentials",
    "invalid_grant": "Yandex rejected the OAuth grant",
    "bad_verification_code": "Yandex rejected the OAuth grant",
    "invalid_scope": "Metrica read permission was not granted",
}
cache: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
request_slots = asyncio.Semaphore(6)

DIMENSIONS = {
    "sources": "lastSignTrafficSource",
    "devices": "deviceCategory",
    "browsers": "browser",
    "os": "operatingSystemRoot",
    "countries": "regionCountry",
    "cities": "regionCity",
    "regions": "regionArea",
    "hours": "hour",
    "weekdays": "dayOfWeek",
    "screens": "screenResolution",
    "entrances": "startURLPath",
    "exits": "endURLPath",
    "newVisitors": "isNewUser",
    "searchEngines": "lastSignSearchEngineRoot",
    "referrers": "externalRefererDomain",
    "adblock": "hasAdBlocker",
    "ages": "ageInterval",
    "gender": "gender",
    "depth": "pageViewsInterval",
    "duration": "visitDurationInterval",
    "utmSource": "UTMSource",
    "utmMedium": "UTMMedium",
    "utmCampaign": "UTMCampaign",
    "languages": "browserLanguage",
    "frequency": "userVisitsInterval",
}
TRAFFIC = ["visits", "users", "pageviews"]
OVERVIEW = [
    *TRAFFIC,
    "bounceRate",
    "avgVisitDurationSeconds",
    "pageDepth",
    "newUsers",
    "percentNewVisitors",
]


class MetricaIntegration(Base):
    __tablename__ = "metrica_integration"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    oauth_client_id: Mapped[str | None] = mapped_column(String(128))
    oauth_client_secret: Mapped[str | None] = mapped_column(Text)
    access: Mapped[str | None] = mapped_column(Text)
    refresh: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    counter_id: Mapped[str | None] = mapped_column(String(32))
    pending_session: Mapped[str | None] = mapped_column(String(64))
    pending_verifier: Mapped[str | None] = mapped_column(Text)
    pending_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Status(BaseModel):
    configured: bool
    vault_available: bool
    client_id: str | None
    connected: bool
    pending: bool
    counter_id: str | None
    expires_at: datetime | None
    can_refresh: bool


class ConnectView(BaseModel):
    url: str
    expires_at: datetime


class OAuthInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$"
        ),
    ]
    client_secret: Annotated[SecretStr, Field(max_length=512)] | None = None
    password: SecretStr = Field(min_length=1, max_length=128)


class CodeInput(BaseModel):
    code: str = Field(min_length=1, max_length=1024, pattern=r"^[!-~]+$")


class CounterInput(BaseModel):
    counter_id: str = Field(pattern=r"^[0-9]{1,20}$")


class TokenResponse(BaseModel):
    access_token: str = Field(min_length=1, max_length=8192)
    refresh_token: str | None = Field(default=None, max_length=8192)
    expires_in: int = Field(gt=0, le=315576000)
    scope: str | None = None


class Counter(BaseModel):
    id: int
    name: str
    site: str | None = None
    status: str | None = None


class Counters(BaseModel):
    counters: list[Counter]


class Dimension(BaseModel):
    name: str | None = None


class ProviderRow(BaseModel):
    dimensions: list[Dimension]
    metrics: list[FiniteFloat | None]


class ProviderReport(BaseModel):
    totals: list[FiniteFloat | None]
    data: list[ProviderRow] = Field(default_factory=list[ProviderRow])
    total_rows: int = 0
    sampled: bool = False
    sample_share: FiniteFloat | None = None


class Goal(BaseModel):
    id: int
    name: str


class Goals(BaseModel):
    goals: list[Goal]


class ReportRow(BaseModel):
    label: str
    values: list[float | None]


class Report(BaseModel):
    columns: list[str]
    totals: list[FiniteFloat | None]
    rows: list[ReportRow]
    total_rows: int
    sampled: bool = False
    sample_share: FiniteFloat | None = None


def vault() -> Fernet:
    try:
        return Fernet(
            (
                settings.metrica_encryption_key.get_secret_value()
                or settings.payment_credentials_key.get_secret_value()
            ).encode("ascii")
        )
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(503, "Metrica encryption key is not configured") from exc


def vault_available() -> bool:
    try:
        vault()
    except HTTPException:
        return False
    return True


def oauth_credentials(row: MetricaIntegration) -> tuple[str, str]:
    if row.oauth_client_id is not None or row.oauth_client_secret is not None:
        if not row.oauth_client_id:
            raise HTTPException(503, "Metrica OAuth is not configured")
        if row.oauth_client_secret is None:
            return row.oauth_client_id, ""
        try:
            client_id, secret = decrypt(row.oauth_client_secret).split(":", 1)
        except ValueError:
            raise HTTPException(503, "Metrica OAuth credentials are invalid") from None
        if client_id != row.oauth_client_id or not secret:
            raise HTTPException(503, "Metrica OAuth credentials are invalid")
        return client_id, secret
    return settings.metrica_client_id, settings.metrica_client_secret.get_secret_value()


def require_config(row: MetricaIntegration) -> tuple[str, str]:
    vault()
    client_id, secret = oauth_credentials(row)
    if not client_id:
        raise HTTPException(503, "Metrica OAuth is not configured")
    return client_id, secret


def encrypt(value: str) -> str:
    return vault().encrypt(value.encode()).decode("ascii")


def decrypt(value: str) -> str:
    try:
        return vault().decrypt(value.encode("ascii")).decode()
    except (InvalidToken, UnicodeError) as exc:
        raise HTTPException(503, "Metrica credentials cannot be decrypted") from exc


def pkce_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def session_key(request: Request) -> str:
    cookie = request.cookies.get(COOKIE)
    if not cookie:
        raise HTTPException(401, "Authentication required")
    return token_digest(cookie)


async def integration(db: AsyncSession, lock: bool = False) -> MetricaIntegration:
    query = select(MetricaIntegration).where(MetricaIntegration.id == 1)
    if lock:
        query = query.with_for_update()
    row = await db.scalar(query)
    if row is None:
        raise HTTPException(503, "Metrica storage unavailable")
    return row


def status_of(row: MetricaIntegration, owner: str) -> Status:
    try:
        _, secret = require_config(row)
    except HTTPException:
        ready, secret = False, ""
    else:
        ready = True
    return Status(
        configured=ready,
        vault_available=vault_available(),
        client_id=row.oauth_client_id or settings.metrica_client_id or None,
        connected=ready and bool(row.access),
        pending=bool(
            row.pending_verifier
            and row.pending_session == owner
            and row.pending_until
            and row.pending_until > datetime.now(UTC)
        ),
        counter_id=row.counter_id,
        expires_at=row.expires_at,
        can_refresh=bool(secret and row.refresh),
    )


def clear_pending(row: MetricaIntegration) -> None:
    row.pending_session = row.pending_verifier = None
    row.pending_until = None


async def request_json[T: BaseModel](
    method: str,
    url: str,
    model: type[T],
    *,
    token: str = "",
    params: dict[str, str] | None = None,
    form: dict[str, str] | None = None,
    use_cache: bool = False,
    force: bool = False,
) -> T:
    key = hashlib.sha256(
        (token + "\0" + url + "\0" + urlencode(sorted((params or {}).items()))).encode()
    ).hexdigest()
    now = monotonic()
    if use_cache and not force and key in cache:
        expiry, content = cache[key]
        if expiry > now:
            cache.move_to_end(key)
            return model.model_validate_json(content)
        del cache[key]
    try:
        async with (
            asyncio.timeout(18),
            request_slots,
            httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client,
        ):
            response = await client.request(
                method,
                url,
                params=params,
                data=form,
                headers={"Authorization": "OAuth " + token} if token else {},
            )
    except (httpx.HTTPError, TimeoutError) as exc:
        raise HTTPException(502, "Yandex API unavailable") from exc
    if (
        url == TOKEN_URL
        and response.status_code in {400, 401, 403}
        and len(response.content) <= 4096
    ):
        # Read only the documented error code. Never relay provider descriptions.
        try:
            failure: object = response.json()
        except ValueError:
            failure = None
        code = cast(dict[str, object], failure).get("error") if isinstance(failure, dict) else None
        if isinstance(code, str) and code in TOKEN_ERRORS:
            raise HTTPException(409, TOKEN_ERRORS[code])
    if response.status_code in {401, 403}:
        raise HTTPException(409, "Yandex access denied; reconnect or check counter permissions")
    if response.status_code == 429:
        raise HTTPException(429, "Yandex API rate limit")
    if response.status_code != 200 or len(response.content) > 2_000_000:
        raise HTTPException(502, "Yandex API returned an unsuccessful response")
    try:
        result = model.model_validate_json(response.content)
    except ValidationError as exc:
        raise HTTPException(502, "Unexpected Yandex API response") from exc
    if use_cache:
        cache[key] = (monotonic() + 600, response.content)
        cache.move_to_end(key)
        while len(cache) > 64:
            cache.popitem(last=False)
    return result


async def exchange_token(row: MetricaIntegration, form: dict[str, str]) -> TokenResponse:
    client_id, secret = require_config(row)
    form = {**form, "client_id": client_id}
    if secret:
        form["client_secret"] = secret
    return await request_json("POST", TOKEN_URL, TokenResponse, form=form)


def store_token(
    row: MetricaIntegration, token: TokenResponse, preserve_refresh: bool = False
) -> None:
    if token.scope is not None and "metrika:read" not in token.scope.split():
        raise HTTPException(409, "Metrica read permission was not granted")
    row.access = encrypt(token.access_token)
    if token.refresh_token:
        row.refresh = encrypt(token.refresh_token)
    elif not preserve_refresh:
        row.refresh = None
    row.expires_at = datetime.now(UTC) + timedelta(seconds=token.expires_in)


async def credentials() -> tuple[str, str | None]:
    async with sessions() as db, db.begin():
        row = await integration(db, lock=True)
        _, secret = require_config(row)
        if not row.access:
            raise HTTPException(409, "Metrica is not connected")
        now = datetime.now(UTC)
        expires_at = row.expires_at
        if expires_at is None or expires_at <= now + timedelta(seconds=60):
            if row.refresh and secret:
                refreshed = await exchange_token(
                    row, {"grant_type": "refresh_token", "refresh_token": decrypt(row.refresh)}
                )
                store_token(row, refreshed, preserve_refresh=True)
            elif expires_at is None or expires_at <= now:
                raise HTTPException(409, "Metrica token expired; reconnect")
        if not row.access:
            raise HTTPException(409, "Metrica is not connected")
        return decrypt(row.access), row.counter_id


@router.get("/status", response_model=Status)
async def status(request: Request, response: Response, _: Actor) -> Status:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        return status_of(await integration(db), session_key(request))


@router.put("/oauth", response_model=Status, dependencies=[Depends(same_origin)])
async def save_oauth(
    payload: OAuthInput, request: Request, response: Response, actor: Actor
) -> Status:
    response.headers["Cache-Control"] = "no-store"
    vault()
    secret = payload.client_secret.get_secret_value().strip() if payload.client_secret else ""
    verified = await reauthenticate(request, payload.password)
    try:
        encrypted_secret = encrypt(payload.client_id + ":" + secret) if secret else None
    except UnicodeEncodeError:
        raise HTTPException(422, "OAuth client secret cannot be encoded") from None
    async with sessions() as db, db.begin():
        await verify_account(db, request, verified)
        row = await integration(db, lock=True)
        # Changing the OAuth client invalidates the previous grant and pending PKCE exchange.
        row.oauth_client_id = payload.client_id
        row.oauth_client_secret = encrypted_secret
        row.access = row.refresh = row.counter_id = None
        row.expires_at = None
        clear_pending(row)
        record(db, actor, "metrica.oauth.updated", "metrica")
        cache.clear()
        return status_of(row, session_key(request))


@router.post("/connect", response_model=ConnectView, dependencies=[Depends(same_origin)])
async def connect(request: Request, response: Response, actor: Actor) -> ConnectView:
    response.headers["Cache-Control"] = "no-store"
    verifier = secrets.token_urlsafe(48)
    expires = datetime.now(UTC) + timedelta(minutes=10)
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await integration(db, lock=True)
        client_id, _ = require_config(row)
        row.pending_session = session_key(request)
        row.pending_verifier = encrypt(verifier)
        row.pending_until = expires
    url = (
        OAUTH
        + "/authorize?"
        + urlencode(
            {
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": REDIRECT_URI,
                "scope": "metrika:read",
                "force_confirm": "yes",
                "code_challenge": pkce_challenge(verifier),
                "code_challenge_method": "S256",
            }
        )
    )
    return ConnectView(url=url, expires_at=expires)


@router.post("/exchange", response_model=Status, dependencies=[Depends(same_origin)])
async def exchange(
    payload: CodeInput, request: Request, response: Response, actor: Actor
) -> Status:
    response.headers["Cache-Control"] = "no-store"
    owner = session_key(request)
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await integration(db, lock=True)
        if (
            not row.pending_verifier
            or row.pending_session != owner
            or not row.pending_until
            or row.pending_until <= datetime.now(UTC)
        ):
            raise HTTPException(409, "Start a new OAuth connection")
        result = await exchange_token(
            row,
            {
                "grant_type": "authorization_code",
                "code": payload.code,
                "code_verifier": decrypt(row.pending_verifier),
            },
        )
        clear_pending(row)
        store_token(row, result)
        row.counter_id = None
        record(db, actor, "metrica.connect", "metrica")
        cache.clear()
        return status_of(row, owner)


@router.post("/disconnect", response_model=Status, dependencies=[Depends(same_origin)])
async def disconnect(request: Request, response: Response, actor: Actor) -> Status:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await integration(db, lock=True)
        row.access = row.refresh = row.counter_id = None
        row.expires_at = None
        clear_pending(row)
        record(db, actor, "metrica.disconnect", "metrica")
        cache.clear()
        return status_of(row, session_key(request))


@router.get("/counters", response_model=list[Counter])
async def counters(response: Response, actor: Actor) -> list[Counter]:
    response.headers["Cache-Control"] = "no-store"
    token, _ = await credentials()
    result = await request_json("GET", API + "/management/v1/counters", Counters, token=token)
    return result.counters


@router.put("/counter", response_model=Status, dependencies=[Depends(same_origin)])
async def select_counter(
    payload: CounterInput, request: Request, response: Response, actor: Actor
) -> Status:
    response.headers["Cache-Control"] = "no-store"
    token, _ = await credentials()
    result = await request_json("GET", API + "/management/v1/counters", Counters, token=token)
    if not any(str(item.id) == payload.counter_id for item in result.counters):
        raise HTTPException(422, "Counter is not available")
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        row = await integration(db, lock=True)
        if not row.access or decrypt(row.access) != token:
            raise HTTPException(409, "Metrica connection changed")
        row.counter_id = payload.counter_id
        record(db, actor, "metrica.counter", "metrica", payload.counter_id)
        cache.clear()
        return status_of(row, session_key(request))


def report_params(
    kind: str, start: date, end: date, counter: str, limit: int, offset: int
) -> tuple[list[str], dict[str, str]]:
    if start > end or (end - start).days > 365 or end > datetime.now(UTC).date():
        raise HTTPException(422, "Report period must be at most 366 days and not in the future")
    columns = TRAFFIC
    prefix = "ym:s:"
    dimension = ""
    if kind == "overview":
        columns = OVERVIEW
    elif kind == "timeseries":
        dimension = "ym:s:date"
        limit = 366
        offset = 1
    elif kind == "pages":
        columns = ["pageviews", "users"]
        prefix = "ym:pv:"
        dimension = "ym:pv:URLPathFull"
    elif kind in DIMENSIONS:
        columns = ["visits", "users"]
        dimension = "ym:s:" + DIMENSIONS[kind]
    elif kind != "goals":
        raise HTTPException(404, "Unknown report")
    params = {
        "ids": counter,
        "date1": start.isoformat(),
        "date2": end.isoformat(),
        "metrics": ",".join(prefix + item for item in columns),
        "limit": str(limit),
        "offset": str(offset),
        "lang": "ru",
    }
    if dimension:
        params["dimensions"] = dimension
        params["sort"] = dimension if kind == "timeseries" else "-" + prefix + columns[0]
    return columns, params


def report_label(kind: str, name: str | None) -> str:
    label = name or "Не определено"  # noqa: RUF001
    if kind in {"pages", "entrances", "exits"}:
        try:
            path = urlsplit(label).path
        except ValueError:
            return "Не определено"  # noqa: RUF001
        if path.startswith("/invite/"):
            return "/invite/…"
        label = path
    return label[:500]


async def goals_report(
    token: str, counter: str, params: dict[str, str], limit: int, offset: int, force: bool
) -> Report:
    result = await request_json(
        "GET",
        API + "/management/v1/counter/" + counter + "/goals",
        Goals,
        token=token,
        use_cache=True,
        force=force,
    )
    selected = result.goals[offset - 1 : offset - 1 + min(limit, 20)]
    rows: list[ReportRow] = []
    sampled = False
    share: float | None = None
    for pos in range(0, len(selected), 5):
        group = selected[pos : pos + 5]
        metrics = ",".join(
            f"ym:s:goal{goal.id}{suffix}"
            for goal in group
            for suffix in ("reaches", "visits", "conversionRate")
        )
        data = await request_json(
            "GET",
            API + "/stat/v1/data",
            ProviderReport,
            token=token,
            params={**params, "metrics": metrics, "limit": "1", "offset": "1"},
            use_cache=True,
            force=force,
        )
        if len(data.totals) != 3 * len(group):
            raise HTTPException(502, "Unexpected Yandex goals report")
        sampled = sampled or data.sampled
        if data.sample_share is not None:
            share = data.sample_share if share is None else min(share, data.sample_share)
        for index, goal in enumerate(group):
            rows.append(
                ReportRow(label=goal.name[:500], values=data.totals[index * 3 : index * 3 + 3])
            )
    return Report(
        columns=["reaches", "goalVisits", "conversionRate"],
        totals=[],
        rows=rows,
        total_rows=len(result.goals),
        sampled=sampled,
        sample_share=share,
    )


@router.get("/report/{kind}", response_model=Report)
async def report(
    kind: str,
    start: date,
    end: date,
    response: Response,
    _: Actor,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=1, le=10000)] = 1,
    force: bool = False,
) -> Report:
    response.headers["Cache-Control"] = "no-store"
    report_params(kind, start, end, "0", limit, offset)
    token, counter = await credentials()
    if not counter or not counter.isascii() or not counter.isdecimal():
        raise HTTPException(409, "Select a Metrica counter")
    columns, params = report_params(kind, start, end, counter, limit, offset)
    if kind == "goals":
        return await goals_report(token, counter, params, limit, offset, force)
    data = await request_json(
        "GET",
        API + "/stat/v1/data",
        ProviderReport,
        token=token,
        params=params,
        use_cache=True,
        force=force,
    )
    if len(data.totals) != len(columns):
        raise HTTPException(502, "Unexpected Yandex report metrics")
    rows: list[ReportRow] = []
    for row in data.data:
        if len(row.metrics) != len(columns):
            raise HTTPException(502, "Unexpected Yandex report row")
        rows.append(
            ReportRow(
                label=report_label(kind, row.dimensions[0].name if row.dimensions else None),
                values=row.metrics,
            )
        )
    return Report(
        columns=columns,
        totals=data.totals,
        rows=rows,
        total_rows=data.total_rows,
        sampled=data.sampled,
        sample_share=data.sample_share,
    )
