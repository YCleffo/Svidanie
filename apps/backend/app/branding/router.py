from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select

from app.admin.audit import record
from app.admin.router import verify_actor
from app.auth.contracts import AccountView
from app.auth.router import current_account, same_origin, sessions
from app.branding.contracts import BrandingUpdate, BrandingView, LandingVideos, PublicBranding
from app.branding.executor import Executor
from app.branding.models import Branding

router = APIRouter(prefix="/api", tags=["branding"])


def view(row: Branding) -> BrandingView:
    return BrandingView(
        name=row.name,
        logoUrl=row.logo_url,
        faviconUrl=row.favicon_url,
        primaryColor=row.primary_color,
        description=row.description,
        seoTitle=row.seo_title,
        contactEmail=row.contact_email,
        supportTelegram=row.support_telegram,
        mediaEnabled=row.media_enabled,
        landingVideos=LandingVideos.model_validate(row.landing_videos),
        hiddenLandingVideoSources=row.hidden_landing_video_sources,
        revision=row.revision,
    )


@router.get("/branding", response_model=PublicBranding)
async def public_branding(response: Response) -> PublicBranding:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        row = await db.get(Branding, 1)
        if row is None:
            raise HTTPException(503, "Branding not initialized")
        return PublicBranding.model_validate(
            view(row).model_dump(exclude={"revision", "hiddenLandingVideoSources"})
        )


@router.get("/admin/branding")
async def admin_branding(
    _: Annotated[AccountView, Depends(current_account)], response: Response
) -> BrandingView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db:
        row = await db.get(Branding, 1)
        if row is None:
            raise HTTPException(503, "Branding not initialized")
        return view(row)


@router.put("/admin/branding", dependencies=[Depends(same_origin)])
async def update_branding(
    payload: BrandingUpdate,
    account: Annotated[AccountView, Depends(current_account)],
    response: Response,
) -> BrandingView:
    response.headers["Cache-Control"] = "no-store"
    async with sessions() as db, db.begin():
        await verify_actor(db, account)
        row = await db.scalar(select(Branding).where(Branding.id == 1).with_for_update())
        if row is None:
            raise HTTPException(503, "Branding not initialized")
        if row.revision != payload.revision:
            raise HTTPException(409, "Settings have changed; reload before saving")
        row.name = payload.name
        row.logo_url = payload.logoUrl
        row.favicon_url = payload.faviconUrl
        row.primary_color = payload.primaryColor
        row.description = payload.description
        row.seo_title = payload.seoTitle
        if "contactEmail" in payload.model_fields_set and row.contact_email != payload.contactEmail:
            try:
                row.contact_email = Executor.email_format(payload.contactEmail)
            except ValueError as exc:
                raise HTTPException(422, "Invalid email") from exc
        if "supportTelegram" in payload.model_fields_set:
            row.support_telegram = payload.supportTelegram
        row.media_enabled = payload.mediaEnabled
        if "landingVideos" in payload.model_fields_set:
            row.landing_videos = payload.landingVideos.model_dump()
        if payload.model_fields_set & {"landingVideos", "hiddenLandingVideoSources"}:
            hidden = (
                payload.hiddenLandingVideoSources
                if "hiddenLandingVideoSources" in payload.model_fields_set
                else row.hidden_landing_video_sources
            )
            row.hidden_landing_video_sources = {
                key: source for key, source in hidden.items() if row.landing_videos.get(key) is None
            }
        row.updated_by = account.id
        row.updated_at = datetime.now(UTC)
        row.revision += 1
        record(db, account, "branding.updated", "platform_branding", f"revision={row.revision}")
        return view(row)
