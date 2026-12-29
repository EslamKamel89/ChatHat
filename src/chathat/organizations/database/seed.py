from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.organizations.models.role import Role
from chathat.organizations.schemas.rbac import Permission


async def seed_shared_roles(session: AsyncSession) -> None:
    roles = [
        {
            "organization_id": None,
            "name": "Member directory reader",
            "permissions": [Permission.MEMBERS_READ.value],
        },
        {
            "organization_id": None,
            "name": "Organization profile reader",
            "permissions": [Permission.ORGANIZATION_READ.value],
        },
    ]
    statement = (
        insert(Role)
        .values(roles)
        .on_conflict_do_nothing(index_elements=[col(Role.scope_id), col(Role.name)])
    )
    await session.exec(statement)
