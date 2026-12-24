"""Provision credentials without passing secrets through the browser or argv."""

import argparse
import getpass

from sqlalchemy import select

from .access import register
from .store import Source, Store, User
from .targets import check_url, connect, schema


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    add = commands.add_parser("source")
    add.add_argument("user_id")
    add.add_argument("label")
    create = commands.add_parser("account")
    create.add_argument("email")
    args = parser.parse_args()
    store = Store()
    with store.session() as db:
        if args.action == "account":
            email = args.email.strip().lower()
            if db.scalar(select(User).where(User.email == email)):
                raise SystemExit("Email already registered")
            user = register(
                db, email, getpass.getpass("New password (12–128 characters): ")
            )
            print("Account ID", user.id)
            return
        user = db.get(User, args.user_id)
        if not user or not user.password:
            raise SystemExit("Enter a registered user ID from Settings.")
        url = getpass.getpass("Read-only SQLAlchemy URL: ")
        dialect = check_url(url, store.production)
        with connect(url, store.production) as conn:
            tables = schema(conn)
        db.add(
            Source(
                owner=user.id,
                name=args.label,
                dialect=dialect,
                secret=store.cipher.encrypt(url.encode()).decode(),
            )
        )
        db.commit()
        print(f"Connection available to {user.id} with {len(tables)} tables.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Provisioning failed. Check account details, URL, TLS and reader permissions."
        ) from None
