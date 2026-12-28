from datetime import datetime

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, ForeignKeyConstraint, Relationship, SQLModel

from chathat.core.database.models import (
    created_at_field,
    organization_id_field,
    primary_key_field,
    updated_at_field,
)
from chathat.organizations.models.organization import Organization


class User(SQLModel, table=True):
    __tablename__ = "users"  # type: ignore

    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        CheckConstraint(
            "email <> '' AND email = lower(btrim(email))",
            name="canonical_email",
        ),
        ForeignKeyConstraint(
            ["role_scope_id", "role_id"],
            ["roles.scope_id", "roles.id"],
            name="fk_users_role_scope_role_id",
        ),
        CheckConstraint(
            "(role_scope_id IS NULL AND role_id IS NULL) OR "
            "(role_scope_id IS NOT NULL AND role_id IS NOT NULL "
            "AND role_scope_id IN (0, organization_id))",
            name="valid_role_scope",
        ),
        CheckConstraint(
            "NOT is_owner OR (role_scope_id IS NULL AND role_id IS NULL)",
            name="owner_has_no_assigned_role",
        ),
    )

    id: int | None = primary_key_field()
    organization_id: int = organization_id_field()
    email: str = Field(max_length=320, unique=True)
    password_hash: str | None = Field(
        default=None,
        max_length=255,
        exclude=True,
        repr=False,
    )
    google_sub: str | None = Field(default=None, max_length=255, unique=True)
    is_owner: bool = Field(default=False)
    role_scope_id: int | None = Field(default=None)
    role_id: int | None = Field(default=None)
    created_at: datetime | None = created_at_field()
    updated_at: datetime | None = updated_at_field()

    organization: Organization = Relationship()
