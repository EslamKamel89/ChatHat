from datetime import datetime

from sqlmodel import DateTime, Field, SQLModel

from chathat.core.database.models import created_at_field, primary_key_field


class PlatformOperator(SQLModel, table=True):
    __tablename__ = "platform_operators"  # type: ignore
    id: int | None = primary_key_field()
    username: str = Field(unique=True, max_length=64)
    password_hash: str = Field(max_length=255, exclude=True, repr=False)
    can_access_staff: bool = False
    disabled: bool = False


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
    target_id: int = Field(foreign_key="platform_operators.id")
    created_at: datetime = created_at_field()
