from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.dependencies.identity import Identity
from chathat.auth.models.user import User
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.request import require_json
from chathat.core.utils.debug import pr
from chathat.organizations.dependencies.rbac import (
    MemberReader,
    OrganizationReader,
    OwnerIdentity,
    OwnerWriteIdentity,
)
from chathat.organizations.models.audit_event import AuditEvent
from chathat.organizations.models.organization import Organization
from chathat.organizations.models.role import Role
from chathat.organizations.schemas.rbac import (
    MemberView,
    OrganizationView,
    RoleAssignment,
    RoleCreated,
    RoleGrant,
    RoleView,
)
from chathat.organizations.services.tenant_queries import (
    assignable_roles,
    custom_roles,
    tenant_users,
)

router = APIRouter(prefix="/organizations")
ResourceId = Annotated[int, Path(ge=1, le=2_147_483_647)]


def role_view(role: Role) -> RoleView:
    assert role.id is not None and role.scope_id is not None
    return RoleView(
        id=role.id,
        name=role.name,
        scope_id=role.scope_id,
        permissions=role.permissions,
    )


async def commit_access_change(
    session: AsyncSession,
    identity: Identity,
    action: str,
    target_kind: str,
    target_id: int,
    details: dict[str, object],
) -> None:
    """
     commit_access_change saves a permission change and its audit record in the same
     database transaction. The route prepares the change first. This helper records
     who made it, then commits both together.
     this is an example input
     ```
     {
         "organization_id": 42,
         "actor_user_id": 101,
         "actor_operator_id": null,
         "action": "member.role_changed",
         "target_kind": "user",
         "target_id": "102",
         "details": {
             "before": [null, null],
             "after": [0, 5]
         }
     }
     ```
     Maya owns North Bicycle Studio (organization_id=42, user_id=101). She assigns Sam
     (user_id=102) the shared Reader role (role_id=5) so he can view the studio’s member
     directory. Sam currently has no role.

    The route first sets Sam’s assignment to (0, 5). The 0 is the shared role’s scope.
    Sam still belongs to organization 42. The helper then stages this audit row:
    """
    session.add(
        AuditEvent(
            organization_id=identity.organization_id,
            actor_user_id=identity.user_id,
            action=action,
            target_kind=target_kind,
            target_id=str(target_id),
            details=details,
        )
    )
    await session.commit()
    pr(action, title="rbac.change.committed")


@router.get("/me")
async def get_my_organization(
    identity: OrganizationReader,
    session: SessionDependency,
    response: Response,
) -> OrganizationView:
    """Return the organization associated with the authenticated session.

    Each dashboard user belongs to exactly one organization. Derive its ID
    from the authenticated identity so callers do not have to supply it in
    the URL. OrganizationReader enforces permission to read the profile.
    """
    query = select(Organization).where(col(Organization.id) == identity.organization_id)
    organization = (await session.exec(query)).one_or_none()
    if organization is None or organization.id is None:
        raise HTTPException(404, "Organization not found")

    response.headers["Cache-Control"] = "no-store"
    return OrganizationView(id=organization.id, name=organization.name)


@router.get("/members")
async def list_members(
    identity: MemberReader,
    session: SessionDependency,
    response: Response,
) -> list[MemberView]:
    members = (await session.exec(tenant_users(identity).order_by(col(User.id)))).all()
    result = []
    for member in members:
        assert member.id is not None
        result.append(
            MemberView(
                id=member.id,
                email=member.email,
                is_owner=member.is_owner,
                role_id=member.role_id,
            )
        )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/roles")
async def list_roles(
    identity: OwnerIdentity,
    session: SessionDependency,
    response: Response,
) -> list[RoleView]:
    roles = (
        await session.exec(assignable_roles(identity).order_by(col(Role.id)))
    ).all()
    response.headers["Cache-Control"] = "no-store"
    return [role_view(role) for role in roles]


@router.post(
    "/roles",
    status_code=201,
    dependencies=[Depends(require_json)],
)
async def create_role(
    payload: RoleCreated,
    identity: OwnerWriteIdentity,
    session: SessionDependency,
    response: Response,
) -> RoleView:
    permissions = sorted(permission.value for permission in payload.permissions)
    """
    INSERT INTO roles (organization_id, name, permissions)
    VALUES (:organization_id, :name, :permissions)
    ON CONFLICT (scope_id, name) DO NOTHING
    RETURNING id, scope_id;
    """
    statement = (
        insert(Role)
        .values(
            organization_id=identity.organization_id,
            name=payload.name,
            permissions=permissions,
        )
        .on_conflict_do_nothing(index_elements=[col(Role.scope_id), col(Role.name)])
        .returning(col(Role.id), col(Role.scope_id))
    )
    created = (await session.exec(statement)).one_or_none()
    if created is None:
        pr("role_name_conflict", title="rbac.role.create.rejected")
        raise HTTPException(409, "Role name already exists in this scope")
    role_id, scope_id = created
    await commit_access_change(
        session,
        identity,
        action="role.created",
        target_kind="role",
        target_id=role_id,
        details={"permissions": permissions},
    )
    response.headers["Cache-Control"] = "no-store"
    return RoleView(
        id=role_id, name=payload.name, scope_id=scope_id, permissions=permissions
    )


@router.put(
    "/roles/{role_id}/permissions",
    dependencies=[Depends(require_json)],
)
async def replace_permissions(
    role_id: ResourceId,
    payload: RoleGrant,
    identity: OwnerWriteIdentity,
    session: SessionDependency,
    response: Response,
) -> RoleView:
    """
    SELECT roles.*
    FROM roles
    WHERE roles.organization_id = :organization_id
    AND roles.id = :role_id
    FOR UPDATE;
    """
    query = custom_roles(identity).where(col(Role.id) == role_id).with_for_update()
    role = (await session.exec(query)).one_or_none()

    if role is None:
        raise HTTPException(404, "Editable role not found")
    # when adding the permissions i also sort them so the check below works
    permissions: list[str] = sorted(
        permission.value for permission in payload.permissions
    )
    view = role_view(role)
    if role.permissions != permissions:
        previous = role.permissions
        role.permissions = permissions
        view.permissions = permissions
        await commit_access_change(
            session,
            identity,
            "role.permissions_changed",
            "role",
            role_id,
            {"before": previous, "after": permissions},
        )
    response.headers["Cache-Control"] = "no-store"
    return view


@router.put(
    "/members/{member_id}/role",
    status_code=204,
    dependencies=[Depends(require_json)],
)
async def assign_role(
    member_id: ResourceId,
    payload: RoleAssignment,
    identity: OwnerWriteIdentity,
    session: SessionDependency,
) -> Response:
    query = tenant_users(identity).where(col(User.id) == member_id).with_for_update()
    member = (await session.exec(query)).one_or_none()
    if member is None:
        raise HTTPException(404, "Member not found")
    if member.is_owner:
        pr("owner_target", title="rbac.assignment.rejected")
        raise HTTPException(409, "Owners cannot receive assigned roles")

    scope_id = None
    if payload.role_id is not None:
        role_query = assignable_roles(identity).where(col(Role.id) == payload.role_id)
        role = (await session.exec(role_query)).one_or_none()
        if role is None:
            raise HTTPException(404, "Assignable role not found")
        assert role.scope_id is not None
        scope_id = role.scope_id

    before = (member.role_scope_id, member.role_id)
    after = (scope_id, payload.role_id)
    if before != after:
        member.role_scope_id, member.role_id = after
        await commit_access_change(
            session,
            identity,
            "member.role_changed",
            "user",
            member_id,
            {"before": before, "after": after},
        )

    return Response(status_code=204, headers={"Cache-Control": "no-store"})
