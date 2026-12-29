from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.models.user import User
from chathat.core.utils.debug import pr
from chathat.organizations.models.organization import Organization


async def resolve_google_account(
    session: AsyncSession,
    *,
    # Google's stable account identifier
    subject: str,
    # verified by Google and normalized by the callback
    email: str,
    # recovered from the stored OAuth flow
    organization_name: str | None,
) -> int:
    result = await session.exec(
        select(col(User.id)).where(col(User.google_sub) == subject)
    )
    linked_user_id = result.one_or_none()
    if linked_user_id is not None:
        pr("Using existing Google link", "auth.google.account.resolved")
        return linked_user_id
    if organization_name is None:
        pr("No linked account", "auth.google.account.unlinked")
        raise HTTPException(404, "Google account is not linked")

    pr("Provisioning organization and owner", "auth.google.account.provisioning")
    organization = Organization(name=organization_name)
    session.add(organization)
    await session.flush()
    assert organization.id is not None
    insert_result = await session.exec(
        insert(User)
        .values(
            organization_id=organization.id,
            email=email,
            google_sub=subject,
            is_owner=True,
        )
        .on_conflict_do_nothing()
        .returning(col(User.id))
    )
    user_id = insert_result.scalar_one_or_none()
    if user_id is None:
        pr("Account uniqueness conflict", "auth.google.account.conflict")
        raise HTTPException(
            status_code=409,
            detail="Google account conflicts with an existing account",
        )
    return user_id


async def link_google_account(
    session: AsyncSession,
    *,
    user_id: int,
    subject: str,
    email: str,
) -> None:
    result = await session.exec(
        select(User)
        .where(col(User.id) == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    user = result.one_or_none()
    if user is None:
        pr("Account is unavailable", "auth.google.link.rejected")
        raise HTTPException(status_code=401, detail="Sign in required")
    if user.email != email:
        pr("Verified email does not match", "auth.google.link.rejected")
        raise HTTPException(status_code=409, detail="Verified Google email must match")
    if user.google_sub is not None and user.google_sub != subject:
        pr("Account has a different Google link", "auth.google.link.rejected")
        raise HTTPException(status_code=409, detail="Account already has a Google link")
    user.google_sub = subject
    await session.flush()
