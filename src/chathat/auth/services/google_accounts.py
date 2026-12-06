from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.models.user import User
from chathat.organizations.models.organization import Organization


async def resolve_google_account(
    session: AsyncSession,
    *,
    subject: str,
    email: str,
    organization_name: str,
) -> int:
    result = await session.exec(select(User).where(col(User.google_sub) == subject))
    linked = result.one_or_none()
    if linked is not None:
        assert linked.id is not None
        return linked.id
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
        raise HTTPException(status_code=401, detail="Sign in required")
    if user.email != email:
        raise HTTPException(status_code=409, detail="Verified Google email must match")
    if user.google_sub is not None and user.google_sub != subject:
        raise HTTPException(status_code=409, detail="Account already has a Google link")
    user.google_sub = subject
    await session.flush()
