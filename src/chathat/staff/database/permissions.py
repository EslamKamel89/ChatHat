from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.staff.models.access import (
    PermissionCode,
    PlatformOperatorPermission,
    PlatformPermission,
)


async def operator_permissions(
    session: AsyncSession, operator_id: int
) -> frozenset[PermissionCode]:
    query = (
        select(PlatformPermission.code)
        .join(PlatformOperatorPermission)
        .where(PlatformOperatorPermission.operator_id == operator_id)
    )
    assigned = set((await session.exec(query)).all())
    return frozenset(code for code in PermissionCode if code.value in assigned)
