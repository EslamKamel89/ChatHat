import asyncio
from secrets import token_urlsafe

import asyncpg
import pytest
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from chathat.core.database.seed import seed_system_data
from chathat.core.tests.database.support import (
    database_resources,
    disposable_database,
    execute,
    migrate,
    scalar,
)
from chathat.staff.commands.bootstrap import manage
from chathat.staff.database.permissions import operator_permissions
from chathat.staff.models.access import PermissionCode, PlatformOperator, StaffEvent


def test_catalog_replay_and_constraints() -> None:
    async def seed(url: URL) -> None:
        async with database_resources(url) as db, db.sessions.begin() as session:
            await seed_system_data(session)
            await seed_system_data(session)

    with disposable_database() as url:
        migrate(url, "head")
        asyncio.run(
            execute(url, "DELETE FROM platform_permissions WHERE code='directory.view'")
        )
        asyncio.run(seed(url))
        assert asyncio.run(
            scalar(
                url, "SELECT array_agg(code ORDER BY code) FROM platform_permissions"
            )
        ) == sorted(code.value for code in PermissionCode)
        with pytest.raises(asyncpg.UniqueViolationError):
            asyncio.run(
                execute(
                    url,
                    "INSERT INTO platform_permissions(code) VALUES ('staff.access')",
                )
            )
        asyncio.run(
            execute(
                url,
                "INSERT INTO platform_operators(username,password_hash,disabled) VALUES ('test','unused',false)",
            )
        )
        link = "INSERT INTO platform_operator_permissions SELECT o.id,p.id FROM platform_operators o CROSS JOIN platform_permissions p"
        asyncio.run(execute(url, link))
        with pytest.raises(asyncpg.UniqueViolationError):
            asyncio.run(execute(url, link))
        for pair in ("-1,1", "1,-1"):
            with pytest.raises(asyncpg.ForeignKeyViolationError):
                asyncio.run(
                    execute(
                        url,
                        f"INSERT INTO platform_operator_permissions VALUES ({pair})",
                    )
                )


def test_concurrent_bulk_changes_are_atomic_and_audited() -> None:
    async def scenario(url: URL) -> None:
        async with database_resources(url) as db:

            async def change(action: str) -> bool:
                async with db.sessions() as session:
                    return await manage(
                        session,
                        action,
                        "alex",
                        permissions=["directory.view", "staff.access", "staff.access"],
                    )

            async with db.sessions() as session:
                for name in ("alex", "sam"):
                    assert await manage(session, "create", name, token_urlsafe())
                for codes in ([], ["staff.access", "members.read"]):
                    with pytest.raises(ValueError):
                        await manage(session, "grant", "alex", permissions=codes)
                assert await manage(
                    session, "grant", "sam", permissions=["staff.access"]
                )

            assert sorted(await asyncio.gather(change("grant"), change("grant"))) == [
                False,
                True,
            ]
            async with db.sessions() as session:
                alex, sam = (
                    await session.exec(
                        select(PlatformOperator).order_by(PlatformOperator.username)
                    )
                ).all()
                assert await operator_permissions(session, alex.id) == frozenset(
                    PermissionCode
                )
                assert await operator_permissions(session, sam.id) == {
                    PermissionCode.STAFF_ACCESS
                }
            assert sorted(await asyncio.gather(change("revoke"), change("revoke"))) == [
                False,
                True,
            ]
            async with db.sessions() as session:
                assert not await operator_permissions(session, alex.id)
                assert await operator_permissions(session, sam.id) == {
                    PermissionCode.STAFF_ACCESS
                }
                query = (
                    select(StaffEvent)
                    .where(StaffEvent.target_id == alex.id)
                    .order_by(StaffEvent.id)
                )
                events = (await session.exec(query)).all()
                assert all(e.actor == "bootstrap" for e in events)
                assert [(e.action, e.permission_code) for e in events] == [
                    ("create", None),
                    ("grant", "directory.view"),
                    ("grant", "staff.access"),
                    ("revoke", "directory.view"),
                    ("revoke", "staff.access"),
                ]
            async with db.sessions() as session:
                assert await manage(session, "disable", "alex")
            with pytest.raises(ValueError, match="Disabled"):
                await change("grant")

    with disposable_database() as url:
        migrate(url, "head")
        asyncio.run(scenario(url))


def test_failed_audit_rolls_back_bulk_grant() -> None:
    async def scenario(url: URL) -> None:
        async with database_resources(url) as db, db.sessions() as session:
            await manage(session, "create", "alex", token_urlsafe())
            await execute(
                url,
                "ALTER TABLE staff_events ADD CONSTRAINT refuse_grant CHECK (permission_code <> 'staff.access')",
            )
            with pytest.raises(IntegrityError):
                await manage(
                    session,
                    "grant",
                    "alex",
                    permissions=["directory.view", "staff.access"],
                )
            assert (
                await scalar(url, "SELECT count(*) FROM platform_operator_permissions")
                == 0
            )
            assert (
                await scalar(
                    url, "SELECT count(*) FROM staff_events WHERE action='grant'"
                )
                == 0
            )

    with disposable_database() as url:
        migrate(url, "head")
        asyncio.run(scenario(url))


def test_missing_catalog_entry_rejects_entire_grant() -> None:
    async def scenario(url: URL) -> None:
        async with database_resources(url) as db, db.sessions() as session:
            assert await manage(session, "create", "alex", token_urlsafe())
            await execute(
                url, "DELETE FROM platform_permissions WHERE code='directory.view'"
            )
            with pytest.raises(ValueError, match="Permission catalog missing"):
                await manage(
                    session,
                    "grant",
                    "alex",
                    permissions=["staff.access", "directory.view"],
                )
            assert (
                await scalar(url, "SELECT count(*) FROM platform_operator_permissions")
                == 0
            )
            assert (
                await scalar(
                    url, "SELECT count(*) FROM staff_events WHERE action='grant'"
                )
                == 0
            )

    with disposable_database() as url:
        migrate(url, "head")
        asyncio.run(scenario(url))
