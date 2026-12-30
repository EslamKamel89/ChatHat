import argparse
import asyncio
import re
from getpass import getpass

from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.services.authentication import hash_password
from chathat.core.database.sessions import create_database
from chathat.core.settings.config import Config
from chathat.staff.models.access import PlatformOperator, StaffEvent, StaffSession


async def manage(
    session: AsyncSession, action: str, username: str, password: str = ""
) -> bool:
    if not re.fullmatch("[a-z][a-z0-9_.-]{2,63}", username):
        raise ValueError(
            "Use 3–64 lowercase username characters starting with a letter"
        )
    async with session.begin():
        if action == "create":
            if not 12 <= len(password) <= 256:
                raise ValueError("Use a password of 12–256 characters")
            result = await session.exec(
                insert(PlatformOperator)
                .values(
                    username=username,
                    password_hash=await hash_password(password),
                    can_access_staff=False,
                    disabled=False,
                )
                .on_conflict_do_nothing(index_elements=["username"])
                .returning(col(PlatformOperator.id))
            )
            target = result.scalar_one_or_none()
            if target is None:
                return False
        else:
            lookup = (
                select(PlatformOperator)
                .where(PlatformOperator.username == username)
                .with_for_update()
            )
            operator = (await session.exec(lookup)).one_or_none()
            if operator is None:
                raise ValueError("Unknown operator")
            target = operator.id
            assert target is not None
            if action == "authorize":
                if operator.disabled:
                    raise ValueError("Disabled operators cannot be authorized")
                if operator.can_access_staff:
                    return False
                operator.can_access_staff = True
            elif action == "disable":
                if operator.disabled:
                    return False
                operator.disabled = True
                operator.can_access_staff = False
                await session.exec(
                    delete(StaffSession).where(col(StaffSession.operator_id) == target)
                )
            else:
                raise ValueError("Unknown action")
        session.add(StaffEvent(actor="bootstrap", action=action, target_id=target))
    return True


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "authorize", "disable"])
    parser.add_argument("username")
    args = parser.parse_args()
    config = Config()  # type: ignore
    if not config.database_url:
        parser.error("Database required")
    password = getpass("Staff password: ") if args.action == "create" else ""
    db = create_database(config.database_url)
    try:
        async with db.sessions() as session:
            changed = await manage(session, args.action, args.username, password)
        print("Updated" if changed else "Unchanged")
    except ValueError as exc:
        parser.error(str(exc))
    finally:
        await db.engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
