from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlmodel import col, select

from chathat.auth.models.session import AuthSession
from chathat.auth.models.user import User
from chathat.auth.services.authentication import TOKEN_PATTERN, session_digest
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.state import AppStateDependency
from chathat.core.utils.debug import pr


@dataclass(frozen=True, slots=True, kw_only=True)
class Identity:
    user_id: int
    organization_id: int
    email: str
    is_owner: bool
    token: str


def cookie_name(secure: bool) -> str:
    return "__Host-chathat_session" if secure else "chathat_session"


def read_token(request: Request, secure: bool) -> str | None:
    token = request.cookies.get(cookie_name(secure))
    return token if token and TOKEN_PATTERN.fullmatch(token) else None


async def require_identity(
    request: Request,
    state: AppStateDependency,
    session: SessionDependency,
):
    token = read_token(request, state.config.environment != "development")
    if not token:
        pr("Session cookie missing or malformed", "auth.session.rejected")
        raise HTTPException(status_code=401, detail="Sign in required")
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
    user = result.one_or_none()
    if user is None or user.id is None:
        pr("No active session matched", "auth.session.rejected")
        raise HTTPException(status_code=401, detail="Sign in required")
    return Identity(
        user_id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        is_owner=user.is_owner,
        token=token,
    )


IdentityDependency = Annotated[Identity, Depends(require_identity)]
