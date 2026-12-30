from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.models.session import AuthSession
from chathat.auth.models.user import User
from chathat.auth.services.authentication import session_digest
from chathat.auth.services.cookies import read_token, secure_cookies
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.state import AppStateDependency
from chathat.core.utils.debug import pr


@dataclass(frozen=True, slots=True, kw_only=True)
class Identity:
    user_id: int
    organization_id: int
    email: str
    is_owner: bool
    google_linked: bool
    token: str


async def find_session_user(session: AsyncSession, token: str) -> User | None:
    result = await session.exec(
        select(User)
        .join(
            AuthSession,
            col(AuthSession.user_id) == col(User.id),
        )
        .where(
            col(AuthSession.token_digest) == session_digest(token),
            col(AuthSession.expires_at) > datetime.now(timezone.utc),
        )
    )
    return result.one_or_none()


async def has_active_session(request: Request, state: AppStateDependency) -> bool:
    token = read_token(request, secure_cookies(state.config))
    if not token or state.database is None:
        return False
    async with state.database.sessions() as session:
        return await find_session_user(session, token) is not None


async def require_identity(
    request: Request,
    state: AppStateDependency,
    session: SessionDependency,
) -> Identity:
    token = read_token(request, secure_cookies(state.config))
    if not token:
        pr("Session cookie missing or malformed", "auth.session.rejected")
        raise SignInRequired()
    user = await find_session_user(session, token)
    if user is None or user.id is None:
        pr("No active session matched", "auth.session.rejected")
        raise SignInRequired()
    return Identity(
        user_id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        is_owner=user.is_owner,
        google_linked=user.google_sub is not None,
        token=token,
    )


class SignInRequired(HTTPException):
    def __init__(self) -> None:
        super().__init__(status_code=401, detail="Sign in required")


IdentityDependency = Annotated[Identity, Depends(require_identity)]
