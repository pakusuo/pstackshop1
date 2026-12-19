"""Operator commands. Run inside the api container:

docker compose exec -T api python -m app.cli promote-admin <email>
"""

import argparse
import asyncio
import sys

from sqlalchemy import update

from app.auth.models import Role, User
from app.infra.db import SessionLocal, engine


async def promote_admin(email: str) -> bool:
    async with SessionLocal() as session:
        result = await session.execute(
            update(User).where(User.email == email).values(role=Role.ADMIN)
        )
        await session.commit()
    await engine.dispose()
    return result.rowcount > 0  # type: ignore[attr-defined]  # CursorResult from an UPDATE


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    promote = sub.add_parser("promote-admin", help="set role=admin for an existing user")
    promote.add_argument("email")
    args = parser.parse_args(argv)

    if not asyncio.run(promote_admin(args.email)):
        print(f"no user with email {args.email}", file=sys.stderr)
        return 1
    print(f"{args.email} is now admin")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
