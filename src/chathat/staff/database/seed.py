from sqlalchemy.dialects.postgresql import insert
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.staff.models.access import PermissionCode, PlatformPermission


async def seed_platform_permissions(session: AsyncSession) -> None:
    await session.exec(
        insert(PlatformPermission)
        .values([{"code": code.value} for code in PermissionCode])
        .on_conflict_do_nothing(index_elements=["code"])
    )
