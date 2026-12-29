from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.dependencies.identity import Identity
from chathat.auth.models.user import User
from chathat.auth.services.authentication import (
    TOKEN_PATTERN,
    hash_password,
    session_digest,
)
from chathat.core.utils.debug import pr
from chathat.organizations.models.audit_event import AuditEvent
from chathat.organizations.models.invitation import Invitation
from chathat.organizations.schemas.invitations import InvitationAcceptance

INVITATION_LIFETIME = timedelta(hours=48)


async def issue_invitation(
    session: AsyncSession, identity: Identity, email: str, is_owner: bool
) -> str:
    token = token_urlsafe(32)
    invitation = Invitation(
        organization_id=identity.organization_id,
        invited_by_user_id=identity.user_id,
        token_digest=session_digest(token),
        email=email.lower(),
        is_owner=is_owner,
        expires_at=datetime.now(timezone.utc) + INVITATION_LIFETIME,
    )
    session.add(invitation)
    await session.flush()
    session.add(invitation_event(invitation, "invitation.created", identity.user_id))
    await session.commit()
    pr("issued", title="invitation.create.committed")
    return token


async def accept_invitation(
    session: AsyncSession, payload: InvitationAcceptance
) -> None:
    token = payload.token.get_secret_value()
    if not TOKEN_PATTERN.fullmatch(token):
        raise HTTPException(404, "Invitation unavailable")

    async with session.begin():
        query = (
            select(Invitation)
            .where(col(Invitation.token_digest) == session_digest(token))
            .with_for_update()
        )
        invitation = (await session.exec(query)).one_or_none()
        if (
            invitation is None
            or invitation.accepted_at is not None
            or invitation.expires_at <= datetime.now(timezone.utc)
        ):
            pr("unavailable", title="invitation.accept.rejected")
            raise HTTPException(404, "Invitation unavailable")

        password_hash = await hash_password(payload.password.get_secret_value())
        user_id = await create_invited_user(session, invitation, password_hash)
        invitation.accepted_at = datetime.now(timezone.utc)
        session.add(invitation_event(invitation, "invitation.accepted", user_id))
    pr("accepted", title="invitation.accept.committed")


async def create_invited_user(
    session: AsyncSession, invitation: Invitation, password_hash: str
) -> int:
    statement = (
        insert(User)
        .values(
            organization_id=invitation.organization_id,
            email=invitation.email,
            password_hash=password_hash,
            is_owner=invitation.is_owner,
        )
        .on_conflict_do_nothing(index_elements=[col(User.email)])
        .returning(col(User.id))
    )
    user_id = (await session.exec(statement)).scalar_one_or_none()
    if user_id is None:
        pr("account_unavailable", title="invitation.accept.rejected")
        raise HTTPException(409, "An account already uses this invitation email")
    return user_id


def invitation_event(
    invitation: Invitation, action: str, actor_user_id: int
) -> AuditEvent:
    return AuditEvent(
        organization_id=invitation.organization_id,
        actor_user_id=actor_user_id,
        action=action,
        target_kind="invitation",
        target_id=str(invitation.id),
        details={"is_owner": invitation.is_owner},
    )
