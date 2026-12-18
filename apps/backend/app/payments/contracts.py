import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.catalog.contracts import Contract

Mode = Literal["disabled", "mock", "yookassa_test", "yookassa_live", "telegram_stars"]
Product = Literal["publication", "edit", "extend30", "extend90", "extend365"]
PublicationTier = Literal["standard", "premium"]
TariffProduct = Literal["publication", "edit", "extend30", "extend90", "extend365", "premium"]
OrderProduct = Literal[
    "publication", "edit", "extend30", "extend90", "extend365", "gift_certificate"
]
AddonProduct = Literal["edit", "extend30", "extend90", "extend365"]
OrderStatus = Literal["creating", "pending", "succeeded", "canceled", "review"]


class TariffView(Contract):
    label: str = Field(min_length=1, max_length=100)
    amount_minor: int = Field(ge=100, le=70000000)
    old_amount_minor: int | None = Field(default=None, ge=100, le=70000000)
    enabled: bool
    revision: int = Field(ge=1)

    @model_validator(mode="after")
    def valid_old_amount(self) -> "TariffView":
        if self.old_amount_minor is not None and self.old_amount_minor <= self.amount_minor:
            raise ValueError("Old price must be greater than the current price")
        return self


class AddonTariff(TariffView):
    product: AddonProduct
    extension_days: int
    edit_credits: int


def normalize_promo(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) else value


PromoCode = Annotated[
    str, BeforeValidator(normalize_promo), Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{2,31}$")
]


class PromoQuote(Contract):
    code: PromoCode
    original_amount_minor: int
    amount_minor: int
    currency: Literal["RUB", "XTR"]


def valid_customer_contact(value: str | None) -> str | None:
    """Email or phone of the payer, used for the fiscal receipt (54-FZ)."""
    if value is None:
        return None
    contact = value.strip()
    if "@" in contact:
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact):
            raise ValueError("Invalid email")
    elif not re.fullmatch(r"\+?[0-9\s()-]{10,20}", contact):
        raise ValueError("Invalid phone")
    return contact


class Checkout(Contract):
    product: Product = "publication"
    publication_tier: PublicationTier = "standard"
    invitation_id: UUID
    revision: int = Field(ge=1)
    tariff_revision: int = Field(ge=1)
    currency: Literal["RUB", "XTR"] = "RUB"
    promo_code: PromoCode | None = None
    expected_amount_minor: int | None = Field(default=None, ge=1)
    customer_contact: str | None = Field(default=None, max_length=254)

    _contact = field_validator("customer_contact")(valid_customer_contact)

    @model_validator(mode="after")
    def valid_promo(self) -> "Checkout":
        if self.publication_tier == "premium" and self.product != "publication":
            raise ValueError("Premium applies only to publication")
        if self.promo_code is not None and self.product != "publication":
            raise ValueError("Promotion is only for publication")
        if self.expected_amount_minor is not None and self.promo_code is None:
            raise ValueError("Expected discounted amount requires a promotion")
        return self


class OrderView(Contract):
    product: OrderProduct = "publication"
    publication_tier: PublicationTier = "standard"
    extension_days: int = 0
    edit_credits: int = 0
    credits_used: int = 0
    benefits_revoked: bool = False
    id: UUID
    invitation_id: UUID | None
    amount_minor: int
    label: str
    mode: Mode
    status: OrderStatus
    confirmation_url: str | None
    promo_code: PromoCode | None = None
    original_amount_minor: int | None = None
    created_at: datetime
    updated_at: datetime


class AdminOrder(Contract):
    product: OrderProduct = "publication"
    publication_tier: PublicationTier = "standard"
    extension_days: int = 0
    edit_credits: int = 0
    credits_used: int = 0
    benefits_revoked: bool = False
    id: UUID
    invitation_id: UUID | None
    amount_minor: int
    label: str
    mode: Mode
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    creator_id: UUID
    provider_id: UUID | None
    promo_code: PromoCode | None = None
    original_amount_minor: int | None = None


class AdminOrderPage(Contract):
    items: list[AdminOrder]
    total: int


class PaymentConfig(Contract):
    mode: Mode
    tariff: TariffView
    premium: TariffView | None = None
    premium_available: bool = False
    available: bool
    addons: list[AddonTariff] = Field(default_factory=list[AddonTariff])
    validity_days: Literal[30] = 30


class ProviderModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Amount(ProviderModel):
    value: str
    currency: str


class Confirmation(ProviderModel):
    confirmation_url: HttpUrl | None = None


class Recipient(ProviderModel):
    account_id: str


class ProviderPayment(ProviderModel):
    id: UUID
    status: Literal["pending", "waiting_for_capture", "succeeded", "canceled"]
    paid: bool
    test: bool
    amount: Amount
    metadata: dict[str, str] = Field(default_factory=lambda: dict[str, str]())
    recipient: Recipient
    confirmation: Confirmation | None = None
    refunded_amount: Amount | None = None


class WebhookObject(ProviderModel):
    id: UUID
    payment_id: UUID | None = None
    metadata: dict[str, str] = Field(default_factory=dict[str, str])


class Webhook(ProviderModel):
    event: Literal[
        "payment.succeeded", "payment.canceled", "payment.waiting_for_capture", "refund.succeeded"
    ]
    object: WebhookObject


class MockResult(Contract):
    outcome: Literal["succeeded", "canceled"]
