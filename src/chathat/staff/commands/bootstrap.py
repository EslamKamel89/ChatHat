import argparse
import asyncio
import re
from collections.abc import Sequence
from getpass import getpass

from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, delete, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.services.authentication import hash_password
from chathat.core.database.sessions import create_database
from chathat.core.settings.config import Config
from chathat.staff.database.permissions import operator_permissions
from chathat.staff.models.access import (
    PermissionCode,
    PlatformOperator,
    PlatformOperatorPermission,
    PlatformPermission,
    StaffEvent,
    StaffSession,
)


async def _change_permissions(
    session: AsyncSession,
    operator: PlatformOperator,
    action: str,
    requested: set[PermissionCode],
) -> bool:
    """The caller holds the operator row lock through the audit commit."""
    target = operator.id
    assert target is not None
    if action == "grant" and operator.disabled:
        raise ValueError("Disabled operators cannot receive permissions")

    current = await operator_permissions(session, target)
    if action == "grant":
        if PermissionCode.STAFF_ACCESS not in (current | requested):
            raise ValueError("Grant staff.access first or include it in this grant")
        changes = requested - current
    else:
        changes = requested & current
    if not changes:
        return False

    lookup = select(PlatformPermission.id).where(
        col(PlatformPermission.code).in_(changes)
    )
    permission_ids = (await session.exec(lookup)).all()
    if len(permission_ids) != len(changes):
        raise ValueError("Permission catalog missing. Start the API to seed it.")

    if action == "grant":
        assignments = [
            {"operator_id": target, "permission_id": permission_id}
            for permission_id in permission_ids
        ]
        await session.exec(insert(PlatformOperatorPermission).values(assignments))
    else:
        revoke = delete(PlatformOperatorPermission).where(
            col(PlatformOperatorPermission.operator_id) == target,
            col(PlatformOperatorPermission.permission_id).in_(permission_ids),
        )
        await session.exec(revoke)

    for code in sorted(changes):
        session.add(
            StaffEvent(
                actor="bootstrap",
                action=action,
                target_id=target,
                permission_code=code.value,
            )
        )
    return True


async def manage(
    session: AsyncSession,
    action: str,
    username: str,
    password: str = "",
    *,
    permissions: Sequence[str] = (),
) -> bool:
    if not re.fullmatch("[a-z][a-z0-9_.-]{2,63}", username):
        raise ValueError(
            "Use 3–64 lowercase username characters starting with a letter"
        )
    requested = {PermissionCode(value) for value in permissions}
    if action in ("grant", "revoke"):
        if not requested:
            raise ValueError("Provide permission codes or --all")
    elif action not in ("create", "disable") or requested:
        raise ValueError("Invalid bootstrap action or permission")

    async with session.begin():
        if action == "create":
            if not 12 <= len(password) <= 256:
                raise ValueError("Use a password of 12–256 characters")
            result = await session.exec(
                insert(PlatformOperator)
                .values(
                    username=username,
                    password_hash=await hash_password(password),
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
            if action == "disable":
                if operator.disabled:
                    return False
                operator.disabled = True
                await _change_permissions(
                    session, operator, "revoke", set(PermissionCode)
                )
            elif not await _change_permissions(session, operator, action, requested):
                return False

            if action == "disable" or (
                action == "revoke" and PermissionCode.STAFF_ACCESS in requested
            ):
                await session.exec(
                    delete(StaffSession).where(col(StaffSession.operator_id) == target)
                )
        if action in ("create", "disable"):
            session.add(StaffEvent(actor="bootstrap", action=action, target_id=target))
    return True


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "grant", "revoke", "disable"])
    parser.add_argument("username")
    parser.add_argument("permissions", nargs="*", type=PermissionCode, metavar="CODE")
    # Optional arguments are defined with a dash prefix.
    parser.add_argument(
        "--all", action="store_true", help="Select all currently supported permissions"
    )
    args = parser.parse_args()
    if args.all and args.permissions:
        parser.error("Choose permission codes or --all")
    permissions = list(PermissionCode) if args.all else args.permissions
    needs_permissions = args.action in ("grant", "revoke")
    if needs_permissions != bool(permissions):
        parser.error("Only grant and revoke require permission codes or --all")
    config = Config()  # type: ignore
    if not config.database_url:
        parser.error("Database required")
    password = getpass("Staff password: ") if args.action == "create" else ""
    db = create_database(config.database_url)
    try:
        async with db.sessions() as session:
            changed = await manage(
                session,
                args.action,
                args.username,
                password,
                permissions=permissions,
            )
        print("Updated" if changed else "Unchanged")
    except ValueError as exc:
        parser.error(str(exc))
    finally:
        await db.engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
