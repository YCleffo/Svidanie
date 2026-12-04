from datetime import UTC, datetime
from secrets import token_hex
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.admin.audit import record
from app.admin.router import Actor, verify_actor
from app.auth.router import same_origin, sessions
from app.auth.security import token_digest
from app.db import Base
from app.identity.models import Creator, CreatorSession
from app.identity.router import COOKIE, CreatorView, me, read_cookie
from app.payments.models import FinanceEvent, PaymentOrder

router = APIRouter(prefix="/api", tags=["community"])
Owner = Annotated[CreatorView, Depends(me)]


class Review(Base):
    __tablename__ = "customer_reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
        CheckConstraint("status IN ('pending','approved','rejected')", name="ck_review_status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), unique=True
    )
    alias: Mapped[str] = mapped_column(String(40))
    body: Mapped[str] = mapped_column(String(600))
    rating: Mapped[int]
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Partner(Base):
    __tablename__ = "partners"
    __table_args__ = (
        CheckConstraint("status IN ('pending','approved','rejected')", name="ck_partner_status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), unique=True
    )
    code: Mapped[str] = mapped_column(String(24), unique=True)
    description: Mapped[str] = mapped_column(String(400))
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Referral(Base):
    __tablename__ = "partner_referrals"
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("creators.id", ondelete="CASCADE"), primary_key=True
    )
    partner_id: Mapped[UUID] = mapped_column(
        ForeignKey("partners.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    alias: str = Field(min_length=1, max_length=40)
    body: str = Field(min_length=10, max_length=600)
    rating: int = Field(ge=1, le=5)
    publish_consent: Literal[True]


class PartnerInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=10, max_length=400)


class ClaimInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[a-f0-9]{24}$")


class Moderation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["approved", "rejected"]


def paid_orders():
    """Only confirmed live captures with positive net value count."""
    capture = (
        select(FinanceEvent.id)
        .where(
            FinanceEvent.order_id == PaymentOrder.id,
            FinanceEvent.kind == "capture",
            FinanceEvent.mode == "yookassa_live",
        )
        .exists()
    )
    refunds = (
        select(func.coalesce(func.sum(FinanceEvent.amount_minor), 0))
        .where(FinanceEvent.order_id == PaymentOrder.id, FinanceEvent.kind == "refund")
        .scalar_subquery()
    )
    return (
        PaymentOrder.mode == "yookassa_live",
        PaymentOrder.status == "succeeded",
        capture,
        refunds < PaymentOrder.amount_minor,
    )


async def lock_owner(db: AsyncSession, owner: Owner, request: Request) -> None:
    row = await db.scalar(select(Creator).where(Creator.id == owner.id).with_for_update())
    token = read_cookie(request, COOKIE)
    valid = token and await db.scalar(
        select(CreatorSession.token_hash).where(
            CreatorSession.creator_id == owner.id,
            CreatorSession.token_hash == token_digest(token),
            CreatorSession.expires_at > datetime.now(UTC),
        )
    )
    if row is None or not valid:
        raise HTTPException(401, "Authentication required")


def review_view(row: Review) -> dict[str, object]:
    return {
        "id": row.id,
        "alias": row.alias,
        "body": row.body,
        "rating": row.rating,
        "status": row.status,
    }


def partner_view(row: Partner) -> dict[str, object]:
    return {
        "id": row.id,
        "code": row.code if row.status == "approved" else None,
        "description": row.description,
        "status": row.status,
    }


@router.get("/reviews")
async def public_reviews(response: Response) -> list[dict[str, object]]:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        eligible = (
            select(PaymentOrder.id)
            .where(PaymentOrder.creator_id == Review.creator_id, *paid_orders())
            .exists()
        )
        rows = await db.scalars(
            select(Review)
            .where(Review.status == "approved", eligible)
            .order_by(Review.created_at.desc())
            .limit(30)
        )
        return [{"id": r.id, "alias": r.alias, "body": r.body, "rating": r.rating} for r in rows]


@router.get("/community/me")
async def community(owner: Owner, response: Response) -> dict[str, object]:
    response.headers["Cache-Control"] = "private, no-store"
    async with sessions() as db:
        review = await db.scalar(select(Review).where(Review.creator_id == owner.id))
        partner = await db.scalar(select(Partner).where(Partner.creator_id == owner.id))
        eligible = await db.scalar(
            select(PaymentOrder.id)
            .where(PaymentOrder.creator_id == owner.id, *paid_orders())
            .limit(1)
        )
        referral = await db.get(Referral, owner.id)
        referred = conversions = 0
        if partner is not None and partner.status == "approved":
            referred = (
                await db.scalar(
                    select(func.count())
                    .select_from(Referral)
                    .where(Referral.partner_id == partner.id)
                )
                or 0
            )
            conversions = (
                await db.scalar(
                    select(func.count(func.distinct(Referral.creator_id)))
                    .select_from(Referral)
                    .join(PaymentOrder, PaymentOrder.creator_id == Referral.creator_id)
                    .where(
                        Referral.partner_id == partner.id,
                        PaymentOrder.created_at >= Referral.created_at,
                        *paid_orders(),
                    )
                )
                or 0
            )
        return {
            "eligible": eligible is not None,
            "review": review_view(review) if review else None,
            "partner": partner_view(partner) if partner else None,
            "referred": referred,
            "conversions": conversions,
            "has_referral": referral is not None,
        }


@router.put("/community/review", dependencies=[Depends(same_origin)])
async def submit_review(payload: ReviewInput, owner: Owner, request: Request) -> dict[str, object]:
    async with sessions() as db, db.begin():
        await lock_owner(db, owner, request)
        if (
            await db.scalar(
                select(PaymentOrder.id)
                .where(PaymentOrder.creator_id == owner.id, *paid_orders())
                .limit(1)
            )
            is None
        ):
            raise HTTPException(403, "Verified purchase required")
        row = await db.scalar(select(Review).where(Review.creator_id == owner.id).with_for_update())
        if row is None:
            row = Review(id=uuid4(), creator_id=owner.id)
            db.add(row)
        row.alias, row.body, row.rating, row.status, row.created_at = (
            payload.alias,
            payload.body,
            payload.rating,
            "pending",
            datetime.now(UTC),
        )
        return review_view(row)


@router.delete("/community/review", status_code=204, dependencies=[Depends(same_origin)])
async def remove_review(owner: Owner, request: Request) -> None:
    async with sessions() as db, db.begin():
        await lock_owner(db, owner, request)
        row = await db.scalar(select(Review).where(Review.creator_id == owner.id).with_for_update())
        if row is not None:
            await db.delete(row)


@router.post("/community/partner", dependencies=[Depends(same_origin)])
async def apply_partner(payload: PartnerInput, owner: Owner, request: Request) -> dict[str, object]:
    async with sessions() as db, db.begin():
        await lock_owner(db, owner, request)
        row = await db.scalar(
            select(Partner).where(Partner.creator_id == owner.id).with_for_update()
        )
        if row is not None:
            raise HTTPException(409, "Application already exists")
        row = Partner(
            id=uuid4(),
            creator_id=owner.id,
            code=token_hex(12),
            description=payload.description,
            status="pending",
            created_at=datetime.now(UTC),
        )
        db.add(row)
        return partner_view(row)


@router.post("/community/referral", status_code=204, dependencies=[Depends(same_origin)])
async def claim_referral(payload: ClaimInput, owner: Owner, request: Request) -> None:
    async with sessions() as db, db.begin():
        await lock_owner(db, owner, request)
        partner = await db.scalar(
            select(Partner).where(Partner.code == payload.code, Partner.status == "approved")
        )
        if partner is None or partner.creator_id == owner.id:
            raise HTTPException(404, "Referral unavailable")
        if (
            await db.get(Referral, owner.id) is not None
            or await db.scalar(
                select(PaymentOrder.id).where(PaymentOrder.creator_id == owner.id).limit(1)
            )
            is not None
        ):
            raise HTTPException(409, "Referral already set or order exists")
        db.add(Referral(creator_id=owner.id, partner_id=partner.id, created_at=datetime.now(UTC)))


@router.get("/admin/community")
async def moderation_queue(
    _: Actor,
    response: Response,
    offset: Annotated[int, Field(ge=0)] = 0,
    review_status: Literal["all", "pending", "approved", "rejected"] = "all",
    review_offset: Annotated[int | None, Field(ge=0)] = None,
    partner_offset: Annotated[int | None, Field(ge=0)] = None,
    review_limit: Annotated[int, Field(ge=1, le=100)] = 30,
    partner_limit: Annotated[int, Field(ge=1, le=100)] = 30,
) -> dict[str, object]:
    response.headers["Cache-Control"] = "private, no-store"
    async with sessions() as db:
        review_query = select(Review)
        if review_status != "all":
            review_query = review_query.where(Review.status == review_status)
        reviews = list(
            await db.scalars(
                review_query.order_by(
                    case((Review.status == "pending", 0), else_=1),
                    Review.created_at.desc(),
                    Review.id,
                )
                .offset(offset if review_offset is None else review_offset)
                .limit(review_limit + 1)
            )
        )
        partners = list(
            await db.scalars(
                select(Partner)
                .order_by(Partner.created_at.desc(), Partner.id)
                .offset(offset if partner_offset is None else partner_offset)
                .limit(partner_limit + 1)
            )
        )
        counts = dict(
            (await db.execute(select(Review.status, func.count()).group_by(Review.status))).all()
        )
        return {
            "reviews": [review_view(r) for r in reviews[:review_limit]],
            "partners": [partner_view(r) for r in partners[:partner_limit]],
            "review_counts": {
                status: counts.get(status, 0) for status in ("pending", "approved", "rejected")
            },
            "partners_total": await db.scalar(select(func.count()).select_from(Partner)) or 0,
            "reviews_more": len(reviews) > review_limit,
            "partners_more": len(partners) > partner_limit,
        }


@router.patch("/admin/community/{kind}/{item_id}", dependencies=[Depends(same_origin)])
async def moderate(
    kind: Literal["review", "partner"], item_id: UUID, payload: Moderation, actor: Actor
) -> dict[str, object]:
    async with sessions() as db, db.begin():
        await verify_actor(db, actor)
        if kind == "review":
            row = await db.scalar(select(Review).where(Review.id == item_id).with_for_update())
            if row is None:
                raise HTTPException(404, "Not found")
            row.status = payload.status
            result = review_view(row)
        else:
            partner = await db.scalar(
                select(Partner).where(Partner.id == item_id).with_for_update()
            )
            if partner is None:
                raise HTTPException(404, "Not found")
            partner.status = payload.status
            result = partner_view(partner)
        record(db, actor, "community." + kind + "." + payload.status, str(item_id))
        return result
