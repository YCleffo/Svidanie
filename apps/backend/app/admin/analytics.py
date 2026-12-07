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
    checkout: int = 0
    paid: int = 0
    paid_test: int = 0
    published: int
    opened: int
    accepted: int
    declined: int
    finished: int


class TemplateConversion(BaseModel):
    template_id: str
    funnel: Funnel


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
    templates: list[TemplateConversion]
    active_creators: int


def aggregate_funnels(items: list[Funnel]) -> Funnel:
    return Funnel.model_validate(
        {key: sum(getattr(item, key) for item in items) for key in Funnel.model_fields}
    )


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
        cohort = (Invitation.created_at >= start, Invitation.created_at < end)
        active_creators = (
            await db.scalar(select(func.count(func.distinct(Invitation.creator_id))).where(*cohort))
            or 0
        )
        # Each invitation counts once, irrespective of payment attempts, duplicate webhooks or paid add-ons.
        # A capture is historical evidence of a payment, even if subsequently refunded.
        checkout = (
            select(PaymentOrder.id)
            .where(
                PaymentOrder.invitation_id == Invitation.id, PaymentOrder.product == "publication"
            )
            .exists()
        )
        capture = (
            select(FinanceEvent.id)
            .join(PaymentOrder, PaymentOrder.id == FinanceEvent.order_id)
            .where(
                PaymentOrder.invitation_id == Invitation.id,
                PaymentOrder.product == "publication",
                FinanceEvent.kind == "capture",
            )
        )
        real_paid = capture.where(
            FinanceEvent.mode.in_(("yookassa_live", "telegram_stars"))
        ).exists()
        test_paid = capture.where(FinanceEvent.mode.in_(("mock", "yookassa_test"))).exists()
        decision = Invitation.response["decision"].astext
        grouped = await db.execute(
            select(
                Invitation.template_id,
                func.count().label("created"),
                func.count().filter(checkout).label("checkout"),
                func.count().filter(real_paid).label("paid"),
                func.count().filter(test_paid).label("paid_test"),
                func.count()
                .filter(Invitation.status.in_(("published", "revoked")))
                .label("published"),
                func.count().filter(Invitation.opened_at.is_not(None)).label("opened"),
                func.count().filter(decision == "accepted").label("accepted"),
                func.count().filter(decision == "declined").label("declined"),
                func.count().filter(decision == "finished").label("finished"),
            )
            .where(*cohort)
            .group_by(Invitation.template_id)
            .order_by(func.count().desc(), Invitation.template_id)
        )
        templates = [
            TemplateConversion(template_id=row["template_id"], funnel=Funnel.model_validate(row))
            for row in grouped.mappings()
        ]
        funnel = aggregate_funnels([item.funnel for item in templates])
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
        pending, review = (
            await db.execute(
                select(
                    func.count().filter(PaymentOrder.status.in_(("creating", "pending"))),
                    func.count().filter(PaymentOrder.status == "review"),
                ).where(PaymentOrder.status.in_(("creating", "pending", "review")))
            )
        ).one()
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
        templates=templates,
        active_creators=active_creators,
    )
