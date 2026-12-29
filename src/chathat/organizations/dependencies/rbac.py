from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import and_
from sqlmodel import col

from chathat.auth.dependencies.identity import Identity, IdentityDependency
from chathat.auth.dependencies.request import CsrfProtectedIdentity
from chathat.auth.models.user import User
from chathat.core.dependencies.database import SessionDependency
from chathat.core.utils.debug import pr
from chathat.organizations.models.organization import Organization
from chathat.organizations.models.role import Role
from chathat.organizations.schemas.rbac import OrganizationView, Permission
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


async def current_role(
    identity: IdentityDependency, session: SessionDependency
) -> Role | None:
    """Read the user's role once per request, including when rendering navigation."""
    if identity.is_owner:
        return None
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
    return (await session.exec(query)).one_or_none()


CurrentRole = Annotated[Role | None, Depends(current_role)]


def has_permission(
    identity: Identity, role: Role | None, permission: Permission
) -> bool:
    if identity.is_owner:
        return True
    return role is not None and permission.value in role.permissions


def require_permission(
    permission: Permission,
) -> Callable[[Identity, Role | None], Awaitable[Identity]]:
    async def check(identity: IdentityDependency, role: CurrentRole) -> Identity:
        if not has_permission(identity, role, permission):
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


async def current_organization(
    identity: OrganizationReader, session: SessionDependency
) -> OrganizationView:
    organization = await session.get(Organization, identity.organization_id)
    if organization is None or organization.id is None:
        raise HTTPException(404, "Organization not found")
    return OrganizationView(id=organization.id, name=organization.name)


CurrentOrganization = Annotated[OrganizationView, Depends(current_organization)]
