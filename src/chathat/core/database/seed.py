from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.organizations.database.seed import seed_shared_roles


async def seed_system_data(session: AsyncSession) -> None:
    await seed_shared_roles(session)
