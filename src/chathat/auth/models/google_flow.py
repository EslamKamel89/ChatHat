from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


class GoogleFlow(SQLModel, table=True):
    __tablename__ = "google_oauth_flows"  # type: ignore
    state_digest: str = Field(primary_key=True, max_length=64)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True), index=True)
    organization_name: str | None = Field(default=None, max_length=200)
    link_session_digest: str | None = Field(default=None, max_length=64)
