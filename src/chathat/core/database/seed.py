from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.organizations.database.seed import seed_shared_roles
from chathat.staff.database.seed import seed_platform_permissions


async def seed_system_data(session: AsyncSession) -> None:
    await seed_shared_roles(session)
    await seed_platform_permissions(session)
