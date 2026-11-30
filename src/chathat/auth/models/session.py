from datetime import datetime

from sqlmodel import DateTime, Field, SQLModel

from chathat.core.database.models import created_at_field, updated_at_field


class AuthSession(SQLModel, table=True):
    __tablename__ = "auth_sessions"  # type: ignore
    token_digest: str = Field(primary_key=True, max_length=64)
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        nullable=False,
        index=True,
    )
    expires_at: datetime = Field(sa_type=DateTime(timezone=True), nullable=False)
    created_at: datetime = created_at_field()
    updated_at: datetime = updated_at_field()
