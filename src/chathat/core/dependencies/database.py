from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.core.dependencies.state import AppStateDependency
from chathat.core.utils.debug import pr


async def provide_session(state: AppStateDependency) -> AsyncGenerator[AsyncSession]:
    if state.database is None:
        pr("Database is unconfigured", "database.session.unavailable")
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )
    try:
        async with state.database.sessions() as session:
            yield session
    except SQLAlchemyError as exc:
        pr(type(exc).__name__, "database.session.failed")
        raise


SessionDependency = Annotated[AsyncSession, Depends(provide_session)]
