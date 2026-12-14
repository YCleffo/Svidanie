"""Issue or revoke access for a reviewer using a regular creator account."""

import argparse
import asyncio
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert

from app.auth.router import sessions
from app.auth.security import hash_password, new_token
from app.db import engine
from app.identity.models import Creator, CreatorSession


async def manage(login: str, days: int | None) -> None:
    password = new_token() if days is not None else None
    encoded = hash_password(password) if password else None
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=days) if days is not None else now
    async with sessions() as db, db.begin():
        if password:
            stmt = insert(Creator).values(
                display_name="Проверка ЮKassa",
                telegram_notifications=False,
                review_login=login,
                review_password_hash=encoded,
                review_expires_at=expires_at,
            )
            result = stmt.on_conflict_do_update(
                index_elements=[Creator.review_login],
                set_={"review_password_hash": encoded, "review_expires_at": expires_at},
                where=Creator.telegram_id.is_(None),
            ).returning(Creator.id)
            creator_id = await db.scalar(result)
        else:
            creator_id = await db.scalar(
                update(Creator)
                .where(Creator.review_login == login, Creator.telegram_id.is_(None))
                .values(review_password_hash=None, review_expires_at=expires_at)
                .returning(Creator.id)
            )
        if creator_id is None:
            raise SystemExit("Review account not found")
        await db.execute(delete(CreatorSession).where(CreatorSession.creator_id == creator_id))
    print(f"Creator ID: {creator_id}\nLogin: {login}")
    if password:
        print(f"Password: {password}\nExpires: {expires_at.isoformat(timespec='seconds')}")
    else:
        print("Review access revoked")


async def run(login: str, days: int | None) -> None:
    try:
        await manage(login, days)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    issue = commands.add_parser("issue", help="Create an account or rotate its password")
    issue.add_argument("--days", type=int, default=14)
    issue.add_argument("login")
    revoke = commands.add_parser("revoke", help="Disable login and end current sessions")
    revoke.add_argument("login")
    args = parser.parse_args()
    login = args.login.strip().casefold()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,63}", login):
        parser.error(
            "Login: 3-64 letters, digits, hyphens or underscores, starting with a letter or digit"
        )
    days = args.days if args.action == "issue" else None
    if days is not None and not 1 <= days <= 30:
        parser.error("--days must be between 1 and 30")
    asyncio.run(run(login, days))


if __name__ == "__main__":
    main()
