from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.admin.router import Actor
from app.auth.router import sessions
from app.identity.models import Creator
from app.invitations.models import Invitation
from app.payments.models import FinanceEvent, PaymentOrder

router = APIRouter(prefix="/api/admin", tags=["administration"])


class Funnel(BaseModel):
    created: int
    published: int
    opened: int
    accepted: int
    declined: int
    finished: int


class Daily(BaseModel):
    day: date
    live_minor: int = 0
    test_minor: int = 0
    live_paid: int = 0
    test_paid: int = 0
    live_refunded_minor: int = 0
    test_refunded_minor: int = 0
    stars_xtr: int = 0
    stars_paid: int = 0
    stars_refunded_xtr: int = 0


class Analytics(BaseModel):
    start: date
    end_exclusive: date
    creators: int
    live_minor: int
    test_minor: int
    live_paid: int
    test_paid: int
    live_refunded_minor: int
    test_refunded_minor: int
    stars_xtr: int = 0
    stars_paid: int = 0
    stars_refunded_xtr: int = 0
    pending: int
    review: int
    funnel: Funnel
    daily: list[Daily]


def period(days: int, today: date) -> tuple[datetime, datetime]:
    end = datetime.combine(today + timedelta(days=1), time.min, tzinfo=UTC)
    return end - timedelta(days=days), end


@router.get("/analytics")
async def analytics(_: Actor, days: Annotated[int, Query(ge=7, le=90)] = 30) -> Analytics:
    start, end = period(days, datetime.now(UTC).date())
    series = {
        start.date() + timedelta(days=i): Daily(day=start.date() + timedelta(days=i))
        for i in range(days)
    }
    async with sessions() as db:
        creators = await db.scalar(select(func.count()).select_from(Creator)) or 0
        # Cohort of retained invitations created in the period, current lifecycle state.
        decision = Invitation.response["decision"].astext
        counts = (
            await db.execute(
                select(
                    func.count(),
                    func.count().filter(Invitation.status.in_(("published", "revoked"))),
                    func.count().filter(Invitation.opened_at.is_not(None)),
                    func.count().filter(decision == "accepted"),
                    func.count().filter(decision == "declined"),
                    func.count().filter(decision == "finished"),
                ).where(Invitation.created_at >= start, Invitation.created_at < end)
            )
        ).one()
        funnel = Funnel(
            created=counts[0],
            published=counts[1],
            opened=counts[2],
            accepted=counts[3],
            declined=counts[4],
            finished=counts[5],
        )
        day = func.date(func.timezone("UTC", FinanceEvent.created_at))
        paid = await db.execute(
            select(
                day,
                FinanceEvent.mode,
                FinanceEvent.kind,
                func.count(),
                func.sum(FinanceEvent.amount_minor),
            )
            .where(FinanceEvent.created_at >= start, FinanceEvent.created_at < end)
            .group_by(day, FinanceEvent.mode, FinanceEvent.kind)
        )
        for day_value, mode, kind, count, amount in paid:
            item = series[day_value]
            if mode == "yookassa_live":
                if kind == "capture":
                    item.live_paid += count
                    item.live_minor += amount
                else:
                    item.live_refunded_minor += amount
            elif mode == "telegram_stars":
                if kind == "capture":
                    item.stars_paid += count
                    item.stars_xtr += amount
                else:
                    item.stars_refunded_xtr += amount
            elif mode in ("mock", "yookassa_test"):
                if kind == "capture":
                    item.test_paid += count
                    item.test_minor += amount
                else:
                    item.test_refunded_minor += amount
        pending = (
            await db.scalar(
                select(func.count())
                .select_from(PaymentOrder)
                .where(PaymentOrder.status.in_(("creating", "pending")))
            )
            or 0
        )
        review = (
            await db.scalar(
                select(func.count())
                .select_from(PaymentOrder)
                .where(PaymentOrder.status == "review")
            )
            or 0
        )
    daily = list(series.values())
    return Analytics(
        start=start.date(),
        end_exclusive=end.date(),
        creators=creators,
        live_minor=sum(item.live_minor for item in daily),
        test_minor=sum(item.test_minor for item in daily),
        live_paid=sum(item.live_paid for item in daily),
        test_paid=sum(item.test_paid for item in daily),
        live_refunded_minor=sum(item.live_refunded_minor for item in daily),
        test_refunded_minor=sum(item.test_refunded_minor for item in daily),
        stars_xtr=sum(item.stars_xtr for item in daily),
        stars_paid=sum(item.stars_paid for item in daily),
        stars_refunded_xtr=sum(item.stars_refunded_xtr for item in daily),
        pending=pending,
        review=review,
        funnel=funnel,
        daily=daily,
    )
