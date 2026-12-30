"""Prepare fictional customer accounts in the local development stack."""

import asyncio
from getpass import getpass

from sqlalchemy.engine import make_url
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.models.user import User
from chathat.auth.services.authentication import hash_password
from chathat.core.database.sessions import create_database
from chathat.core.settings.config import Config
from chathat.organizations.models.organization import Organization
from chathat.organizations.models.role import Role  # noqa: F401 - User foreign key


async def seed(session: AsyncSession, password: str) -> int:
    if not 12 <= len(password) <= 256:
        raise ValueError("Use a demo password of 12–256 characters")
    created = 0
    async with session.begin():
        for name in ("Northstar", "Cedar"):
            owner = f"{name.lower()}.owner@example.com"
            member = f"{name.lower()}.member@example.com"
            lookup = select(User.email, User.is_owner, User.organization_id).where(
                col(User.email).in_([owner, member])
            )
            accounts = (await session.exec(lookup)).all()
            if accounts:
                _, _, organization_id = accounts[0]
                organization = await session.get(Organization, organization_id)
                expected = {
                    (owner, True, organization_id),
                    (member, False, organization_id),
                }
                if (
                    organization is None
                    or organization.name != name
                    or set(accounts) != expected
                ):
                    raise ValueError("Conflicting demo accounts")
                continue
            organization = Organization(name=name)
            session.add(organization)
            await session.flush()
            assert organization.id is not None
            for email in (owner, member):
                session.add(
                    User(
                        email=email,
                        organization_id=organization.id,
                        is_owner=email == owner,
                        password_hash=await hash_password(password),
                    )
                )
            created += 1
    return created


async def run(config: Config) -> None:
    if config.environment != "development" or not config.database_url:
        raise SystemExit("Development only")
    url = make_url(config.database_url.get_secret_value())
    target = (url.host, url.port, url.database, url.username)
    if target != ("db", 5432, "chathat", "chathat") or url.query:
        raise SystemExit("Local development database required")
    db = create_database(config.database_url)
    try:
        async with db.sessions() as session:
            count = await seed(session, getpass("Fictional customer password: "))
        print(f"Created {count} organizations")
    finally:
        await db.engine.dispose()


if __name__ == "__main__":
    asyncio.run(run(Config()))  # type: ignore
