"""Safe one-time administrative account bootstrap commands."""
from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .config import Settings
from .db import make_engine, make_session_factory
from .models import Role, User
from .security import hash_password, validate_password


def create_admin(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    try:
        with factory() as session:
            existing = session.scalar(
                select(User.id).join(User.roles).where(Role.slug == "administrator")
            )
            if existing is not None:
                print("An administrator account already exists. Use the authenticated user-management API.", file=sys.stderr)
                return 2
            role = session.scalar(select(Role).where(Role.slug == "administrator"))
            if role is None:
                print("System roles are missing. Run 'alembic upgrade head' first.", file=sys.stderr)
                return 2
            password = getpass.getpass("Initial administrator password: ")
            confirmation = getpass.getpass("Confirm password: ")
            if password != confirmation:
                print("Passwords do not match.", file=sys.stderr)
                return 2
            try:
                validate_password(password)
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 2
            user = User(
                username=args.username.strip().lower(),
                email=args.email.strip().lower(),
                full_name=args.full_name.strip(),
                password_hash=hash_password(password),
                is_active=True,
                must_change_password=False,
                roles=[role],
            )
            session.add(user)
            session.commit()
            print(f"Administrator account created: {user.username} ({user.id})")
            return 0
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RISE identity administration")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="create the initial named administrator account")
    admin.add_argument("--username", required=True)
    admin.add_argument("--email", required=True)
    admin.add_argument("--full-name", required=True)
    args = parser.parse_args(argv)
    if args.command == "create-admin":
        return create_admin(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
