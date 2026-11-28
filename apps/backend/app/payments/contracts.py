from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.catalog.contracts import Contract

Mode = Literal["disabled", "mock", "yookassa_test", "yookassa_live"]
OrderStatus = Literal["creating", "pending", "succeeded", "canceled", "review"]


class TariffView(Contract):
    label: str = Field(min_length=1, max_length=100)
    amount_minor: int = Field(ge=100, le=70000000)
    enabled: bool
    revision: int = Field(ge=1)


class Checkout(Contract):
    invitation_id: UUID
    revision: int = Field(ge=1)
    tariff_revision: int = Field(ge=1)


class OrderView(Contract):
    id: UUID
    invitation_id: UUID
    amount_minor: int
    label: str
    mode: Mode
    status: OrderStatus
    confirmation_url: str | None
    created_at: datetime
    updated_at: datetime


class AdminOrder(Contract):
    id: UUID
    invitation_id: UUID
    amount_minor: int
    label: str
    mode: Mode
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    creator_id: UUID
    provider_id: UUID | None


class AdminOrderPage(Contract):
    items: list[AdminOrder]
    total: int


class PaymentConfig(Contract):
    mode: Mode
    tariff: TariffView
    available: bool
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


class Webhook(ProviderModel):
    event: Literal["payment.succeeded", "payment.canceled", "payment.waiting_for_capture"]
    object: WebhookObject


class MockResult(Contract):
    outcome: Literal["succeeded", "canceled"]
