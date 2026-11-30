import re
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe

from anyio import CapacityLimiter, to_thread
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlmodel import col, delete
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.models.session import AuthSession

SESSION_LIFETIME = timedelta(hours=8)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
PASSWORD_HASHER = PasswordHasher()
PASSWORD_WORKERS = CapacityLimiter(4)
DUMMY_HASH = PASSWORD_HASHER.hash(token_urlsafe(32))


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(
        PASSWORD_HASHER.hash, password, limiter=PASSWORD_WORKERS
    )


def verify_hash(encoded: str, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


async def verify_password(encoded: str | None, password: str) -> bool:
    valid = await to_thread.run_sync(
        verify_hash, encoded or DUMMY_HASH, password, limiter=PASSWORD_WORKERS
    )
    return encoded is not None and valid


def session_digest(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


def csrf_token(token: str) -> str:
    return sha256(b"chathat:csrf:" + token.encode("ascii")).hexdigest()


def issue_session(session: AsyncSession, user_id: int) -> str:
    token = token_urlsafe(32)
    session.add(
        AuthSession(
            token_digest=session_digest(token),
            user_id=user_id,
            expires_at=datetime.now(timezone.utc) + SESSION_LIFETIME,
        )
    )
    return token


async def revoke_session(session: AsyncSession, token: str) -> None:
    await session.exec(
        delete(AuthSession).where(
            col(AuthSession.token_digest) == session_digest(token)
        )
    )
