from collections.abc import Callable, Coroutine
from typing import Any, TypeVar

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.params import Depends
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from starlette.types import Message

from chathat.auth.dependencies.identity import (
    IdentityDependency,
    cookie_name,
    read_token,
)
from chathat.auth.dependencies.request import (
    CsrfProtectedIdentity,
    require_auth_request_header,
)
from chathat.auth.models.user import User
from chathat.auth.schemas.sessions import Credentials, Registration, SignedIn
from chathat.auth.services.authentication import (
    SESSION_LIFETIME,
    csrf_token,
    hash_password,
    issue_session,
    revoke_session,
    verify_password,
)
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.request import require_json
from chathat.core.dependencies.state import AppStateDependency
from chathat.core.utils.debug import pr
from chathat.organizations.models.organization import Organization

router = APIRouter()
MAX_CREDENTIAL_BODY_BYTES = 8 * 1024


class CredentialRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            bytes_received = 0

            async def receive_limited() -> Message:
                nonlocal bytes_received
                message = await request.receive()
                if message["type"] == "http.request":
                    bytes_received += len(message.get("body", b""))
                    if bytes_received > MAX_CREDENTIAL_BODY_BYTES:
                        pr(
                            {"limit_bytes": MAX_CREDENTIAL_BODY_BYTES},
                            "auth.credentials.oversized",
                        )
                        raise HTTPException(
                            status_code=413, detail="Request body too large"
                        )
                return message

            try:
                return await handler(Request(request.scope, receive=receive_limited))
            except RequestValidationError:
                pr("Account input failed validation", "auth.credentials.rejected")
                return JSONResponse(
                    status_code=422,
                    content={"detail": "Invalid account input"},
                    headers={"Cache-Control": "no-store"},
                )

        return handle


credentials_router = APIRouter(route_class=CredentialRoute)


def set_session_cookie(response: Response, token: str, secure: bool) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        key=cookie_name(secure),
        value=token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        secure=secure,
        samesite="lax",
    )


@credentials_router.post(
    "/auth/register",
    status_code=201,
    dependencies=[
        Depends(require_auth_request_header),
        Depends(require_json),
    ],
)
async def register(
    registration: Registration,
    request: Request,
    response: Response,
    state: AppStateDependency,
    session: SessionDependency,
) -> SignedIn:
    pr("Creating organization and owner", "auth.register.started")
    email = registration.email.lower()
    encoded = await hash_password(registration.password.get_secret_value())
    secure = state.config.environment != "development"
    previous_token = read_token(request, secure)
    async with session.begin():
        organization = Organization(name=registration.organization_name)
        session.add(organization)
        await session.flush()
        assert organization.id is not None
        organization_id = organization.id
        result = await session.exec(
            insert(User)
            .values(
                organization_id=organization_id,
                email=email,
                password_hash=encoded,
                is_owner=True,
            )
            .on_conflict_do_nothing(index_elements=[col(User.email)])
            .returning(col(User.id))
        )
        user_id = result.scalar_one_or_none()
        if user_id is None:
            pr("Account already exists", "auth.register.conflict")
            raise HTTPException(status_code=409, detail="Account already exists")
        if previous_token is not None:
            await revoke_session(session, previous_token)
        token = issue_session(session, user_id)
    set_session_cookie(response, token, secure)
    pr(
        {"previous_cookie_present": previous_token is not None},
        "auth.register.succeeded",
    )
    return SignedIn(
        user_id=user_id,
        organization_id=organization_id,
        email=email,
        is_owner=True,
        csrf_token=csrf_token(token),
    )


@credentials_router.post(
    "/auth/login",
    dependencies=[
        Depends(require_auth_request_header),
        Depends(require_json),
    ],
)
async def login(
    credentials: Credentials,
    request: Request,
    response: Response,
    state: AppStateDependency,
    session: SessionDependency,
) -> SignedIn:
    secure = state.config.environment != "development"
    previous_token = read_token(request, secure)
    async with session.begin():
        result = await session.exec(
            select(User).where(col(User.email) == credentials.email.lower())
        )
        user = result.one_or_none()

    encoded = user.password_hash if user is not None else None
    valid = await verify_password(encoded, credentials.password.get_secret_value())
    if not valid or user is None or user.id is None:
        pr("Credentials were rejected", "auth.login.rejected")
        raise HTTPException(status_code=401, detail="Invalid email or password")
    async with session.begin():
        if previous_token is not None:
            await revoke_session(session, previous_token)
        token = issue_session(session, user.id)
    set_session_cookie(response, token, secure)
    pr({"previous_cookie_present": previous_token is not None}, "auth.login.succeeded")
    return SignedIn(
        user_id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        is_owner=user.is_owner,
        csrf_token=csrf_token(token),
    )


@router.get("/dashboard", response_model=SignedIn)
async def dashboard(
    request: Request, response: Response, identity: IdentityDependency
) -> SignedIn | RedirectResponse:
    if "text/html" in request.headers.get("accept", ""):
        return RedirectResponse(
            "/dashboard/view",
            status_code=303,
            headers={"Cache-Control": "no-store", "Vary": "Accept"},
        )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Vary"] = "Accept"
    pr("Authenticated session accepted", "auth.dashboard.succeeded")
    return SignedIn(
        user_id=identity.user_id,
        organization_id=identity.organization_id,
        email=identity.email,
        is_owner=identity.is_owner,
        csrf_token=csrf_token(identity.token),
    )


@router.post("/auth/logout", status_code=204)
async def logout(
    identity: CsrfProtectedIdentity,
    state: AppStateDependency,
    session: SessionDependency,
) -> Response:
    await revoke_session(session, identity.token)
    await session.commit()

    secure = state.config.environment != "development"
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        key=cookie_name(secure),
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )
    pr("Session revocation committed", "auth.logout.succeeded")
    return response
