from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.branding.contracts import LandingVideoKind
from app.db import Base


class Branding(Base):
    __tablename__ = "platform_branding"
    __table_args__ = (CheckConstraint("id = 1", name="ck_platform_branding_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None] = mapped_column(String(100))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    favicon_url: Mapped[str | None] = mapped_column(String(500))
    primary_color: Mapped[str] = mapped_column(String(7))
    description: Mapped[str] = mapped_column(String(300))
    seo_title: Mapped[str | None] = mapped_column(String(120))
    contact_email: Mapped[str | None] = mapped_column(String(254))
    support_telegram: Mapped[str | None] = mapped_column(String(32))
    executor: Mapped[dict[str, str | None]] = mapped_column(
        JSONB, server_default=text("""'{"website":"https://lovrenta.ru"}'::jsonb""")
    )
    media_enabled: Mapped[bool]
    landing_videos: Mapped[dict[str, str | None]] = mapped_column(JSONB)
    hidden_landing_video_sources: Mapped[dict[LandingVideoKind, str | None]] = mapped_column(
        JSONB, server_default=text("'{}'")
    )
    revision: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_by: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("accounts.id", ondelete="SET NULL")
    )
