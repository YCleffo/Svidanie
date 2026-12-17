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
    TemplateColors,
    TemplateContent,
    Theme,
)

Status = Literal["draft", "published", "revoked"]
Decision = Literal["accepted", "declined", "finished"]
ResponseMode = Literal["greeting", "invitation"]
MEETING_FIELDS: tuple[Choice, ...] = ("date", "time", "place", "food", "drinks", "activity")
ChoiceOwner = Literal["author", "recipient", "omitted"]
GiftKind = Literal["birthday", "winter", "spring", "defender", "valentine"]
GIFT_CATEGORIES: dict[str, GiftKind] = {
    "birthday": "birthday",
    "new-year": "winter",
    "spring": "spring",
    "february-23": "defender",
    "valentine": "valentine",
}


class Snapshot(Contract):
    category_id: Slug
    category_label: str
    icon: Icon
    template: TemplateContent


Stage = Literal[
    "opening",
    "message",
    "decision",
    "preferences",
    "accepted",
    "declined",
    "finished",
    "gift",
    "wish",
]
Button = Literal["open", "continue", "accept", "decline", "finish", "reveal"]
OptionField = Literal["place", "food", "drinks", "activity"]


class Opening(Contract):
    mode: Literal["none", "envelope", "scheduled", "scratch", "pin"]
    effect: Literal["none", "confetti", "hearts", "sparkles", "stars", "petals", "balloons"] = (
        "confetti"
    )
    timing: Literal["absolute", "on_open"] = "absolute"
    delay_seconds: int = Field(default=60, ge=60, le=86400)
    hint: str = Field(default="", max_length=240)
    scratch_color: str = Field(default="#FF3D7F", pattern=r"^#[0-9a-fA-F]{6}$")
    pin_question: str = Field(default="", max_length=240)
    pin_digits: int = Field(default=6, ge=1, le=8)


class MeetingLocation(Contract):
    latitude: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
    longitude: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
    address: Annotated[str, Field(max_length=300)] = ""
    source: Literal["manual", "geoapify"] = "manual"


def validate_meeting_values(values: dict[Choice, str]) -> None:
    if "date" in values:
        value = values["date"]
        if len(value) != 10 or date.fromisoformat(value).isoformat() != value:
            raise ValueError("Invalid date")
    if "time" in values:
        value = values["time"]
        if len(value) != 5 or time.fromisoformat(value).strftime("%H:%M") != value:
            raise ValueError("Invalid time")


MeetingField = Literal["date", "time", "place"]


class MeetingPlan(Contract):
    negotiate: bool = False
    date_options: list[str] = Field(default_factory=list, max_length=7)
    time_options: list[str] = Field(default_factory=list, max_length=7)
    owners: dict[Choice, ChoiceOwner] = Field(
        default_factory=dict[Choice, ChoiceOwner], max_length=6
    )
    values: dict[Choice, Annotated[str, Field(min_length=1, max_length=120)]] = Field(
        default_factory=dict[Choice, str], max_length=6
    )
    location: MeetingLocation | None = None

    @model_validator(mode="after")
    def valid_plan(self) -> "MeetingPlan":
        validate_meeting_values(self.values)
        for value in self.date_options:
            validate_meeting_values({"date": value})
        for value in self.time_options:
            validate_meeting_values({"time": value})
        if len(set(self.date_options)) != len(self.date_options) or len(
            set(self.time_options)
        ) != len(self.time_options):
            raise ValueError("Duplicate meeting options")
        if (self.date_options and self.owners.get("date", "recipient") != "recipient") or (
            self.time_options and self.owners.get("time", "recipient") != "recipient"
        ):
            raise ValueError("Unexpected meeting options")
        if self.negotiate and all(
            self.owners.get(field) == "omitted" for field in ("date", "time", "place")
        ):
            raise ValueError("Select at least one meeting field")
        for field in self.values:
            if self.owners.get(field) != "author":
                raise ValueError("Unexpected fixed meeting value")
        if self.location is not None and self.owners.get("place") != "author":
            raise ValueError("Unexpected fixed meeting location")
        for field, owner in self.owners.items():
            if (
                owner == "author"
                and field not in self.values
                and not (field == "place" and self.location is not None)
            ):
                raise ValueError("Missing fixed meeting value")
        return self


class GiftPlan(Contract):
    kind: GiftKind
    surprise: str = Field(default="", max_length=240)
    handover: str = Field(default="", max_length=120)


class GiftReply(Contract):
    choice: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=240)


class ExtraPage(Contract):
    title: str = Field(default="", max_length=80)
    message: str = Field(default="", max_length=500)
    photo_id: UUID | None = None

    @model_validator(mode="after")
    def nonempty(self) -> "ExtraPage":
        self.title = self.title.strip()
        self.message = self.message.strip()
        if not self.title and not self.message and self.photo_id is None:
            raise ValueError("Page must contain text or a photo")
        return self


class ScenarioCustomization(Contract):
    pages: list[ExtraPage] = Field(default_factory=list[ExtraPage], max_length=5)
    meeting: MeetingPlan | None = None
    gift: GiftPlan | None = None
    opening: Opening | None = None
    titles: dict[Stage, Annotated[str, Field(max_length=120)]] = Field(
        default_factory=dict[Stage, str], max_length=9
    )
    buttons: dict[Button, Annotated[str, Field(max_length=60)]] = Field(
        default_factory=dict[Button, str], max_length=6
    )
    options: dict[
        OptionField,
        Annotated[
            list[Annotated[str, Field(min_length=1, max_length=120)]],
            Field(max_length=30),
        ],
    ] = Field(default_factory=dict[OptionField, list[str]], max_length=4)
    photos: dict[Stage, UUID] = Field(default_factory=dict[Stage, UUID], max_length=9)
    media_layout: dict[UUID, Literal["above", "below", "background", "step"]] = Field(
        default_factory=dict[UUID, Literal["above", "below", "background", "step"]], max_length=5
    )

    @model_validator(mode="after")
    def validate_options(self) -> "ScenarioCustomization":
        for options in self.options.values():
            if self.meeting is None and not 1 <= len(options) <= 6:
                raise ValueError("Legacy invitations require 1 to 6 options")
            if len({item.casefold() for item in options}) != len(options):
                raise ValueError("Duplicate answer options")
        return self


class InvitationPersonalization(Contract):
    scenario: ScenarioCustomization = Field(default_factory=ScenarioCustomization)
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
        if (self.mode == "greeting") != (reply.decision == "finished"):
            return False
        if reply.gift is not None and self.scenario.gift is None:
            return False
        if reply.decision == "accepted" and self.scenario.meeting is not None:
            plan = self.scenario.meeting
            for field, owner in plan.owners.items():
                if owner == "author" and reply.answers.get(field) != plan.values.get(field):
                    return False
                if owner == "omitted" and field in reply.answers:
                    return False
            if plan.owners.get("place") == "author" and reply.location != plan.location:
                return False
            if plan.owners.get("place") == "omitted" and reply.location is not None:
                return False
            return True
        if reply.decision == "accepted" and (
            not {"date", "time"}.issubset(reply.answers)
            or (not reply.answers.get("place", "").strip() and reply.location is None)
        ):
            return False
        for field, choices in self.scenario.options.items():
            if field != "place" and field in reply.answers and reply.answers[field] not in choices:
                return False
        return True


class AccessSettings(Contract):
    opens_at: AwareDatetime | None = None
    pin: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    opening_pin: str | None = Field(default=None, pattern=r"^[0-9]{1,8}$")

    @model_validator(mode="after")
    def validate_pin_fields(self) -> "AccessSettings":
        if "pin" in self.model_fields_set and "opening_pin" in self.model_fields_set:
            raise ValueError("Specify only one PIN field")
        return self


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
    location: MeetingLocation | None = None
    gift: GiftReply | None = None
    decision: Decision
    answers: dict[Choice, Annotated[str, Field(min_length=1, max_length=120)]] = Field(
        default_factory=lambda: dict[Choice, str](), max_length=6
    )

    @model_validator(mode="after")
    def valid_answers(self) -> "RecipientReply":
        if self.decision != "accepted" and (self.answers or self.location is not None):
            raise ValueError("Unexpected answers")
        if self.gift is not None and self.decision != "finished":
            raise ValueError("Unexpected gift reply")
        if "date" in self.answers:
            date.fromisoformat(self.answers["date"])
        if "time" in self.answers:
            value = self.answers["time"]
            if len(value) != 5:
                raise ValueError("Invalid time")
            time.fromisoformat(value)
        return self


class MeetingDetails(Contract):
    date: str = Field(default="", max_length=10)
    time: str = Field(default="", max_length=5)
    place: str = Field(default="", max_length=120)
    location: MeetingLocation | None = None

    @model_validator(mode="after")
    def valid_details(self) -> "MeetingDetails":
        if self.date:
            validate_meeting_values({"date": self.date})
        if self.time:
            validate_meeting_values({"time": self.time})
        self.place = self.place.strip()
        return self

    def allowed(self, fields: list[MeetingField]) -> bool:
        return not (
            ("date" not in fields and self.date)
            or ("time" not in fields and self.time)
            or ("place" not in fields and (self.place or self.location))
        )

    def complete(self, fields: list[MeetingField]) -> bool:
        return all(
            bool(getattr(self, field)) or (field == "place" and self.location is not None)
            for field in fields
        )


class MeetingAgreement(Contract):
    version: int = Field(ge=1)
    status: Literal["pending", "confirmed", "cancelled"]
    proposer: Literal["author", "recipient"]
    fields: list[MeetingField] = Field(min_length=1, max_length=3)
    details: MeetingDetails
    updated_at: datetime

    @classmethod
    def initial(cls, plan: MeetingPlan, reply: RecipientReply, now: datetime) -> "MeetingAgreement":
        fields: list[MeetingField] = [
            field for field in ("date", "time", "place") if plan.owners.get(field) != "omitted"
        ]
        return cls(
            version=1,
            status="pending",
            proposer="recipient",
            fields=fields,
            details=MeetingDetails(
                date=reply.answers.get("date", "") if "date" in fields else "",
                time=reply.answers.get("time", "") if "time" in fields else "",
                place=reply.answers.get("place", "") if "place" in fields else "",
                location=reply.location if "place" in fields else None,
            ),
            updated_at=now,
        )


class MeetingAction(Contract):
    version: int = Field(ge=1)
    action: Literal["propose", "confirm", "cancel"]
    details: MeetingDetails | None = None

    @model_validator(mode="after")
    def valid_action(self) -> "MeetingAction":
        if (self.action == "propose") != (self.details is not None):
            raise ValueError("Details required only for a proposal")
        return self


class MediaView(Contract):
    id: UUID
    kind: Literal["image", "audio", "video"]


class InvitationView(Contract):
    edit_credits: int = 0
    pending_payment: bool = False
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
    meeting_agreement: MeetingAgreement | None = None


class AccessStatus(Contract):
    server_time: datetime
    opens_at: datetime | None
    state: Literal["ready", "scheduled", "pin_required"]
    pin_question: str = ""
    pin_digits: int = 6
    hint: str = ""


class UnlockRequest(Contract):
    pin: str = Field(pattern=r"^[0-9]{1,8}$")


class PublicInvitation(Contract):
    category_id: Slug | None = None
    title: str
    default_message: str
    icon: Icon
    animation: Animation
    colors: TemplateColors | None = None
    content: InvitationContent
    attachments: list[MediaView]
    responded: bool
    expires_at: datetime
    meeting_agreement: MeetingAgreement | None = None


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
