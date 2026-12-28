from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Permission(StrEnum):
    ORGANIZATION_READ = "organization.read"
    MEMBERS_READ = "members.read"


class RoleGrant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permissions: set[Permission] = Field(max_length=len(Permission))


class RoleCreated(RoleGrant):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class RoleAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # The assignment accepts only role_id, with null meaning revoke.
    role_id: int | None = Field(ge=1, le=2_147_483_647)


class RoleView(BaseModel):
    id: int
    name: str
    scope_id: int
    permissions: list[str]


class OrganizationView(BaseModel):
    id: int
    name: str


class MemberView(BaseModel):
    id: int
    email: str
    is_owner: bool
    role_id: int | None
