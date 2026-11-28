from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.models import AuditEvent
from app.auth.contracts import AccountView


def record(
    db: AsyncSession, actor: AccountView, action: str, target: str, detail: str = ""
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor.id, actor_login=actor.login, action=action, target=target, detail=detail
        )
    )
