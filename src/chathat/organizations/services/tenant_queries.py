from sqlmodel import col, select
from sqlmodel.sql.expression import SelectOfScalar

from chathat.auth.dependencies.identity import Identity
from chathat.auth.models.user import User
from chathat.organizations.models.role import Role


def tenant_users(identity: Identity) -> SelectOfScalar[User]:
    return select(User).where(col(User.organization_id) == identity.organization_id)


def assignable_roles(identity: Identity) -> SelectOfScalar[Role]:
    return select(Role).where(col(Role.scope_id).in_((0, identity.organization_id)))


def custom_roles(identity: Identity) -> SelectOfScalar[Role]:
    return select(Role).where(col(Role.organization_id) == identity.organization_id)
