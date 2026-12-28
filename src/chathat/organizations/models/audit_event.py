from datetime import datetime

from sqlalchemy import BigInteger
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from chathat.core.database.models import created_at_field


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_events"  # type: ignore
    id: int | None = Field(default=None, sa_type=BigInteger, primary_key=True)
    organization_id: int | None = Field(
        default=None, foreign_key="organizations.id", nullable=True, index=True
    )
    # actor_user_id and actor_operator_id are historical identifiers. They record who performed the action so the audit event can survive deletion of the actor’s account.
    # A customer dashboard User who belongs to an organization. This includes organization owners.
    actor_user_id: int | None = Field(default=None)
    # 	A future internal ChatHat PlatformOperator with platform permissions and no customer organization membership.
    actor_operator_id: int | None = Field(default=None, sa_type=BigInteger)
    action: str = Field(max_length=80)
    target_kind: str = Field(max_length=80)
    target_id: str = Field(max_length=100)
    details: dict[str, object] = Field(sa_type=JSONB, nullable=False)
    created_at: datetime | None = created_at_field()
