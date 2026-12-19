import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from app.admin.metrica import MetricaIntegration
from app.admin.models import AuditEvent
from app.auth.models import Account, AdminTelegramChallenge, Session
from app.branding.models import Branding
from app.catalog.models import Category, Template, TemplateVersion
from app.config import settings
from app.core.installation import InstallationState
from app.db import Base, engine
from app.engagement import Partner, Referral, Review
from app.homefaq import HomeFaqItem
from app.identity.models import Creator, CreatorSession, InitReplay, LoginChallenge
from app.identity.telegram_notifications import TelegramNotification
from app.invitations.delivery import ScheduledDelivery
from app.invitations.models import Invitation, InvitationAttachment
from app.invitations.presets import VisualPreset
from app.invitations.reminders import MeetingReminder
from app.legal import LegalRevision
from app.media.models import MediaAsset
from app.payments.credentials import MerchantCredential
from app.payments.models import (
    FinanceEvent,
    GiftCertificate,
    PaymentOrder,
    Promotion,
    RefundOperation,
    Tariff,
)
from app.payments.stars_models import StarsPayment, StarsTariff
from app.payments.stars_receipts import StarsReceipt
from app.support import SupportAttachment, SupportMessage, SupportTicket

assert (
    Partner.__table__ is not None
    and Referral.__table__ is not None
    and Review.__table__ is not None
    and HomeFaqItem.__table__ is not None
    and MetricaIntegration.__table__ is not None
    and AuditEvent.__table__ is not None
    and Account.__table__ is not None
    and AdminTelegramChallenge.__table__ is not None
    and Session.__table__ is not None
    and Branding.__table__ is not None
    and Creator.__table__ is not None
    and CreatorSession.__table__ is not None
    and TelegramNotification.__table__ is not None
    and InitReplay.__table__ is not None
    and LoginChallenge.__table__ is not None
    and LegalRevision.__table__ is not None
    and SupportTicket.__table__ is not None
    and SupportMessage.__table__ is not None
    and SupportAttachment.__table__ is not None
    and MediaAsset.__table__ is not None
    and Invitation.__table__ is not None
    and InvitationAttachment.__table__ is not None
    and ScheduledDelivery.__table__ is not None
    and MeetingReminder.__table__ is not None
    and VisualPreset.__table__ is not None
    and MerchantCredential.__table__ is not None
    and InstallationState.__table__ is not None
    and PaymentOrder.__table__ is not None
    and Promotion.__table__ is not None
    and GiftCertificate.__table__ is not None
    and FinanceEvent.__table__ is not None
    and RefundOperation.__table__ is not None
    and Tariff.__table__ is not None
    and StarsPayment.__table__ is not None
    and StarsReceipt.__table__ is not None
    and StarsTariff.__table__ is not None
    and Category.__table__ is not None
    and Template.__table__ is not None
    and TemplateVersion.__table__ is not None
)


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url.render_as_string(hide_password=False),
        target_metadata=Base.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    def migrate(connection: Connection) -> None:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()

    async with engine.connect() as connection:
        await connection.run_sync(migrate)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
