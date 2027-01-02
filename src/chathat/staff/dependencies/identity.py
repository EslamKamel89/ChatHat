from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import Depends, Request
from sqlmodel import select

from chathat.auth.services.authentication import (
    TOKEN_PATTERN,
    csrf_token,
    session_digest,
)
from chathat.auth.services.cookies import secure_cookies
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.state import AppStateDependency
from chathat.core.utils.debug import pr
from chathat.staff.database.permissions import operator_permissions
from chathat.staff.models.access import PermissionCode, PlatformOperator, StaffSession


@dataclass(frozen=True, slots=True, kw_only=True)
class StaffIdentity:
    operator_id: int
    permissions: frozenset[PermissionCode]
    token_digest: str = field(repr=False)
    csrf: str = field(repr=False)

    def has_permission(self, code: PermissionCode) -> bool:
        return code in self.permissions


StaffFailure = Literal["expired", "invalid", "forbidden", "login_failed"]


class StaffAccessDenied(Exception):
    def __init__(self, reason: StaffFailure) -> None:
        super().__init__(reason)
        self.reason = reason


def cookie_name(secure: bool) -> str:
    return "__Host-chathat_staff" if secure else "chathat_staff"


async def require_staff_identity(
    request: Request, state: AppStateDependency, session: SessionDependency
) -> StaffIdentity:
    name = cookie_name(secure_cookies(state.config))
    token = request.cookies.get(name, "")
    if not TOKEN_PATTERN.fullmatch(token):
        pr("invalid_cookie", "staff.session.rejected")
        raise StaffAccessDenied("expired")

    digest = session_digest(token)
    active_session = (
        select(
            StaffSession.operator_id,
            PlatformOperator.disabled,
        )
        .join(PlatformOperator)
        .where(
            StaffSession.token_digest == digest,
            StaffSession.expires_at > datetime.now(timezone.utc),
        )
    )
    active = (await session.exec(active_session)).one_or_none()
    if active is None:
        pr("no_active_session", "staff.session.rejected")
        raise StaffAccessDenied("expired")
    operator_id, disabled = active
    permissions = await operator_permissions(session, operator_id)
    if disabled or PermissionCode.STAFF_ACCESS not in permissions:
        pr("forbidden", "staff.session.rejected")
        raise StaffAccessDenied("forbidden")
    return StaffIdentity(
        operator_id=operator_id,
        permissions=permissions,
        token_digest=digest,
        csrf=csrf_token(token),
    )


StaffIdentityDependency = Annotated[StaffIdentity, Depends(require_staff_identity)]
