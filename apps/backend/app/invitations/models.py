from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.catalog.models import TemplateVersion
from app.db import Base
from app.identity.models import Creator
from app.media.models import MediaAsset


class Invitation(Base):
    __tablename__ = "invitations"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    creator_id: Mapped[UUID] = mapped_column(ForeignKey(f"{Creator.__tablename__}.id"), index=True)
    template_id: Mapped[str] = mapped_column(String(64))
    template_version: Mapped[int]
    snapshot: Mapped[dict[str, object]] = mapped_column(JSONB)
    content: Mapped[dict[str, object]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(12), index=True)
    token: Mapped[str | None] = mapped_column(String(64), unique=True)
    revision: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pin_hash: Mapped[str | None] = mapped_column(String(160))
    pin_failed_attempts: Mapped[int] = mapped_column(default=0)
    pin_locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    response: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    meeting_agreement: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notify_attempts: Mapped[int]
    notify_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class InvitationAttachment(Base):
    __tablename__ = "invitation_attachments"
    __table_args__ = (
        UniqueConstraint("invitation_id", "position"),
        CheckConstraint("position BETWEEN 0 AND 4", name="ck_invitation_attachment_position"),
    )
    invitation_id: Mapped[UUID] = mapped_column(
        ForeignKey("invitations.id", ondelete="CASCADE"), primary_key=True
    )
    media_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{MediaAsset.__tablename__}.id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )
    position: Mapped[int]


assert TemplateVersion.__table__ is not None

Index(
    "ix_invitations_creator_created_id", Invitation.creator_id, Invitation.created_at, Invitation.id
)

Index("ix_invitations_created_id", Invitation.created_at, Invitation.id)
