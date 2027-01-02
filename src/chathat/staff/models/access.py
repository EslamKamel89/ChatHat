from datetime import datetime
from enum import StrEnum

from sqlmodel import DateTime, Field, SQLModel

from chathat.core.database.models import created_at_field, primary_key_field


class PlatformOperator(SQLModel, table=True):
    __tablename__ = "platform_operators"  # type: ignore
    id: int | None = primary_key_field()
    username: str = Field(unique=True, max_length=64)
    password_hash: str = Field(max_length=255, exclude=True, repr=False)
    disabled: bool = False


class PermissionCode(StrEnum):
    STAFF_ACCESS = "staff.access"
    DIRECTORY_VIEW = "directory.view"


class PlatformPermission(SQLModel, table=True):
    __tablename__ = "platform_permissions"  # type: ignore
    id: int | None = primary_key_field()
    code: str = Field(unique=True, max_length=128)


class PlatformOperatorPermission(SQLModel, table=True):
    __tablename__ = "platform_operator_permissions"  # type: ignore
    operator_id: int = Field(primary_key=True, foreign_key="platform_operators.id")
    permission_id: int = Field(primary_key=True, foreign_key="platform_permissions.id")


class StaffSession(SQLModel, table=True):
    __tablename__ = "staff_sessions"  # type: ignore
    token_digest: str = Field(primary_key=True, max_length=64)
    operator_id: int = Field(foreign_key="platform_operators.id", index=True)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))


class StaffEvent(SQLModel, table=True):
    __tablename__ = "staff_events"  # type: ignore
    id: int | None = primary_key_field()
    actor: str = Field(max_length=64)
    action: str = Field(max_length=32)
    permission_code: str | None = Field(default=None, max_length=128)
    target_id: int = Field(foreign_key="platform_operators.id")
    created_at: datetime = created_at_field()
