import argparse
import asyncio
import getpass
import sys

from sqlalchemy import select

from app.auth.models import Account
from app.auth.router import sessions
from app.auth.security import hash_password
from app.db import engine


async def create(login: str, password: str) -> None:
    login = login.strip().casefold()
    if not 1 <= len(login) <= 100 or not 12 <= len(password) <= 128:
        raise SystemExit("Login: 1-100 characters; password: 12-128 characters")
    try:
        async with sessions() as db, db.begin():
            existing = await db.scalar(select(Account.id).where(Account.login == login))
            if existing is not None:
                raise SystemExit("Account already exists")
            db.add(Account(login=login, password_hash=hash_password(password), role="admin"))
    finally:
        await engine.dispose()
    print("Administrator created")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("login")
    parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args()
    login: str = args.login
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Repeat password: "):
            raise SystemExit("Passwords differ")
    asyncio.run(create(login, password))


if __name__ == "__main__":
    main()
