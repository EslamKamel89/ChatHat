from datetime import datetime, timezone
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import col, delete, select

from chathat.auth.services.authentication import (
    SESSION_LIFETIME,
    TOKEN_PATTERN,
    session_digest,
    verify_password,
)
from chathat.auth.services.cookies import secure_cookies
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.state import AppStateDependency
from chathat.core.utils.debug import pr
from chathat.staff.database.permissions import operator_permissions
from chathat.staff.dependencies.identity import (
    StaffAccessDenied,
    StaffIdentityDependency,
    cookie_name,
)
from chathat.staff.models.access import (
    PermissionCode,
    PlatformOperator,
    StaffEvent,
    StaffSession,
)

router = APIRouter(prefix="/staff")
templates = Jinja2Templates(
    directory=[
        Path(__file__).resolve().parents[1] / "templates",
        Path(__file__).resolve().parents[2] / "core" / "templates",
    ]
)
PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
}


def render_login(request: Request, *, failed: bool = False) -> Response:
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "failed": failed,
            "reload_url": "/staff/login" if failed else None,
        },
        status_code=401 if failed else 200,
        headers=PAGE_HEADERS,
    )


def require_staff_origin(request: Request, state: AppStateDependency) -> None:
    if request.headers.getlist("origin") != [state.config.public_origin]:
        pr("invalid_origin", "staff.login.rejected")
        raise StaffAccessDenied("invalid")


@router.get("/login")
async def login_page(request: Request) -> Response:
    return render_login(request)


@router.post("/login", dependencies=[Depends(require_staff_origin)])
async def login(
    request: Request,
    state: AppStateDependency,
    session: SessionDependency,
    username: Annotated[str, Form(min_length=1, max_length=64, pattern=r"^[^\x00]+$")],
    password: Annotated[str, Form(min_length=1, max_length=256)],
) -> Response:
    secure = secure_cookies(state.config)
    name = cookie_name(secure)
    async with session.begin():
        lookup = (
            select(PlatformOperator)
            .where(PlatformOperator.username == username)
            .with_for_update()
        )
        operator = (await session.exec(lookup)).one_or_none()
        encoded = operator.password_hash if operator is not None else None
        valid = await verify_password(encoded, password)
        if operator is None or not valid or operator.disabled or operator.id is None:
            pr("denied", "staff.login.rejected")
            raise StaffAccessDenied("login_failed")
        permissions = await operator_permissions(session, operator.id)
        if PermissionCode.STAFF_ACCESS not in permissions:
            pr("denied", "staff.login.rejected")
            raise StaffAccessDenied("login_failed")
        previous = request.cookies.get(name, "")
        if TOKEN_PATTERN.fullmatch(previous):
            await session.exec(
                delete(StaffSession).where(
                    col(StaffSession.token_digest) == session_digest(previous)
                )
            )
        token = token_urlsafe(32)
        session.add(
            StaffSession(
                token_digest=session_digest(token),
                operator_id=operator.id,
                expires_at=datetime.now(timezone.utc) + SESSION_LIFETIME,
            )
        )
        session.add(
            StaffEvent(
                actor=f"operator:{operator.id}", action="login", target_id=operator.id
            )
        )
    pr("issued", "staff.login.committed")
    response = RedirectResponse("/staff", 303, headers={"Cache-Control": "no-store"})
    response.set_cookie(
        name,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        secure=secure,
        httponly=True,
        samesite="strict",
    )
    return response


@router.get("")
async def home(request: Request, identity: StaffIdentityDependency) -> Response:
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "csrf": identity.csrf,
            "show_directory": identity.has_permission(PermissionCode.DIRECTORY_VIEW),
        },
        headers=PAGE_HEADERS,
    )


@router.post("/logout")
async def logout(
    identity: StaffIdentityDependency,
    state: AppStateDependency,
    session: SessionDependency,
    csrf: Annotated[str, Form()],
) -> Response:
    if not compare_digest(csrf.encode(), identity.csrf.encode()):
        pr("invalid_csrf", "staff.logout.rejected")
        raise StaffAccessDenied("invalid")

    revoked = await session.exec(
        delete(StaffSession).where(
            col(StaffSession.token_digest) == identity.token_digest,
            col(StaffSession.operator_id) == identity.operator_id,
        )
    )
    if revoked.rowcount != 1:
        raise StaffAccessDenied("expired")
    session.add(
        StaffEvent(
            actor=f"operator:{identity.operator_id}",
            action="logout",
            target_id=identity.operator_id,
        )
    )
    await session.commit()
    pr("revoked", "staff.logout.committed")
    secure = secure_cookies(state.config)
    response = RedirectResponse(
        "/staff/login", 303, headers={"Cache-Control": "no-store"}
    )
    response.delete_cookie(
        cookie_name(secure), secure=secure, httponly=True, samesite="strict"
    )
    return response
