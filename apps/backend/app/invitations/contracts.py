from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from app.catalog.contracts import (
    Animation,
    Background,
    Choice,
    Contract,
    Icon,
    Slug,
    TemplateContent,
    Theme,
)

Status = Literal["draft", "published", "revoked"]
Decision = Literal["accepted", "declined", "finished"]
ResponseMode = Literal["greeting", "invitation"]
MEETING_FIELDS: tuple[Choice, ...] = ("date", "time", "place", "food", "activity")


class Snapshot(Contract):
    category_id: Slug
    category_label: str
    icon: Icon
    template: TemplateContent


class InvitationPersonalization(Contract):
    recipient: str = Field(max_length=40)
    message: str = Field(max_length=240)
    theme: Theme
    background: Background = Field(default_factory=Background)


class InvitationContent(InvitationPersonalization):
    mode: ResponseMode
    background: Background = Field(default_factory=Background)

    @classmethod
    def from_template(
        cls, payload: InvitationPersonalization, template: TemplateContent
    ) -> "InvitationContent":
        return cls(
            **payload.model_dump(exclude={"background"}),
            mode=template.mode,
            background=payload.background
            if "background" in payload.model_fields_set
            else template.background.default,
        )

    def accepts(self, reply: "RecipientReply") -> bool:
        return (self.mode == "greeting") == (reply.decision == "finished")


class AccessSettings(Contract):
    opens_at: AwareDatetime | None = None
    pin: str | None = Field(default=None, pattern=r"^[0-9]{6}$")


class AttachmentSettings(AccessSettings):
    media_ids: list[UUID] = Field(default_factory=lambda: list[UUID](), max_length=5)

    @model_validator(mode="after")
    def valid_attachments(self) -> "AttachmentSettings":
        if len(set(self.media_ids)) != len(self.media_ids):
            raise ValueError("Duplicate attachments")
        return self


class InvitationCreate(AttachmentSettings):
    template_id: Slug
    template_version: int = Field(ge=1)
    content: InvitationPersonalization


class InvitationUpdate(AttachmentSettings):
    revision: int = Field(ge=1)
    content: InvitationPersonalization


class RecipientReply(Contract):
    decision: Decision
    answers: dict[Choice, Annotated[str, Field(min_length=1, max_length=120)]] = Field(
        default_factory=lambda: dict[Choice, str](), max_length=5
    )

    @model_validator(mode="after")
    def valid_answers(self) -> "RecipientReply":
        if self.decision != "accepted" and self.answers:
            raise ValueError("Unexpected answers")
        if "date" in self.answers:
            date.fromisoformat(self.answers["date"])
        if "time" in self.answers:
            value = self.answers["time"]
            if len(value) != 5:
                raise ValueError("Invalid time")
            time.fromisoformat(value)
        return self


class MediaView(Contract):
    id: UUID
    kind: Literal["image", "audio", "video"]


class InvitationView(Contract):
    id: UUID
    template_id: str
    template_version: int
    snapshot: Snapshot
    content: InvitationContent
    attachments: list[MediaView]
    status: Status
    token: str | None
    opens_at: datetime | None
    pin_enabled: bool
    expires_at: datetime | None
    revision: int
    created_at: datetime
    opened_at: datetime | None
    response: RecipientReply | None
    responded_at: datetime | None


class AccessStatus(Contract):
    opens_at: datetime | None
    state: Literal["ready", "scheduled", "pin_required"]


class UnlockRequest(Contract):
    pin: str = Field(pattern=r"^[0-9]{6}$")


class PublicInvitation(Contract):
    title: str
    default_message: str
    icon: Icon
    animation: Animation
    content: InvitationContent
    attachments: list[MediaView]
    responded: bool
    expires_at: datetime


class AdminInvitation(Contract):
    id: UUID
    creator_id: UUID
    status: Status
    revision: int
    created_at: datetime
    opened_at: datetime | None
    responded_at: datetime | None


class AdminInvitationPage(Contract):
    items: list[AdminInvitation]
    total: int
