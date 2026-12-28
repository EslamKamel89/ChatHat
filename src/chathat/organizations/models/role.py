from datetime import datetime

from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import CheckConstraint, Column, Computed, Field, Integer, SQLModel

from chathat.core.database.models import primary_key_field


# One table holds tenant-owned and system-managed roles. A NULL organization_id
# marks a shared role. PostgreSQL generates scope_id as 0 for shared roles and
# as the organization ID for tenant roles.
#
# The user assignment constraint allows only scope 0 or the user's own org.
# The composite foreign key verifies that the role exists in that exact scope.
# Shared roles still grant access only within the user's own organization.
class Role(SQLModel, table=True):
    __tablename__ = "roles"  # type: ignore
    __table_args__ = (
        CheckConstraint(
            "organization_id IS NULL OR organization_id > 0",
            name="positive_organization_scope",
        ),
        UniqueConstraint("scope_id", "id", name="uq_roles_scope_id_id"),
        UniqueConstraint("scope_id", "name", name="uq_roles_scope_id_name"),
    )
    id: int | None = primary_key_field()
    organization_id: int | None = Field(
        default=None, foreign_key="organizations.id", index=True
    )
    scope_id: int | None = Field(
        default=None,
        sa_column=Column(
            Integer,
            Computed("COALESCE(organization_id, 0)", persisted=True),
            nullable=False,
        ),
    )
    name: str = Field(max_length=80)
    permissions: list[str] = Field(sa_type=JSONB, nullable=False)
