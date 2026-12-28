from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import and_
from sqlmodel import col, select

from chathat.auth.dependencies.identity import Identity, IdentityDependency
from chathat.auth.dependencies.request import CsrfProtectedIdentity
from chathat.auth.models.user import User
from chathat.core.dependencies.database import SessionDependency
from chathat.core.utils.debug import pr
from chathat.organizations.models.role import Role
from chathat.organizations.schemas.rbac import Permission
from chathat.organizations.services.tenant_queries import assignable_roles


def check_owner(identity: Identity) -> Identity:
    if not identity.is_owner:
        pr("owner_required", title="rbac.access.denied")
        raise HTTPException(403, "Organization owner required")
    return identity


def require_owner(identity: IdentityDependency) -> Identity:
    return check_owner(identity)


def require_owner_write(identity: CsrfProtectedIdentity) -> Identity:
    return check_owner(identity)


def require_permission(
    permission: Permission,
) -> Callable[[Identity, SessionDependency], Awaitable[Identity]]:
    async def check(
        identity: IdentityDependency,
        session: SessionDependency,
    ) -> Identity:
        if identity.is_owner:
            return identity
        """
        SELECT r.*
        FROM roles AS r
        INNER JOIN users AS u
            ON u.role_scope_id = r.scope_id
        AND u.role_id = r.id
        WHERE r.scope_id IN (0, :organization_id)
        AND u.id = :user_id
        AND u.organization_id = :organization_id;
        """
        query = (
            assignable_roles(identity)
            .join(
                User,
                and_(
                    col(User.role_scope_id) == col(Role.scope_id),
                    col(User.role_id) == col(Role.id),
                ),
            )
            .where(
                col(User.id) == identity.user_id,
                col(User.organization_id) == identity.organization_id,
            )
        )
        role = (await session.exec(query)).one_or_none()
        if role is None or permission.value not in role.permissions:
            pr(permission.value, title="rbac.permission.denied")
            raise HTTPException(403, "Permission required")
        return identity

    return check


OwnerIdentity = Annotated[Identity, Depends(require_owner)]
OwnerWriteIdentity = Annotated[Identity, Depends(require_owner_write)]
OrganizationReader = Annotated[
    Identity, Depends(require_permission(Permission.ORGANIZATION_READ))
]
MemberReader = Annotated[Identity, Depends(require_permission(Permission.MEMBERS_READ))]
