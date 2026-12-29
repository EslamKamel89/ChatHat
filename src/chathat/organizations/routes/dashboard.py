from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import EmailStr
from sqlmodel import col

from chathat.auth.dependencies.identity import IdentityDependency, has_active_session
from chathat.auth.dependencies.request import require_auth_request_header
from chathat.auth.models.user import User
from chathat.auth.services.authentication import csrf_token
from chathat.core.dependencies.database import SessionDependency
from chathat.core.dependencies.request import require_json
from chathat.core.dependencies.state import AppStateDependency
from chathat.organizations.dependencies.rbac import (
    CurrentOrganization,
    CurrentRole,
    MemberReader,
    OwnerIdentity,
    OwnerWriteIdentity,
    has_permission,
)
from chathat.organizations.models.role import Role
from chathat.organizations.schemas.invitations import InvitationAcceptance
from chathat.organizations.schemas.rbac import Permission
from chathat.organizations.services.invitations import (
    accept_invitation,
    issue_invitation,
)
from chathat.organizations.services.tenant_queries import assignable_roles, tenant_users

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")
PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
}


def interactive_page(
    request: Request, template: str, **context: object
) -> HTMLResponse:
    nonce = token_urlsafe(24)
    policy = PAGE_HEADERS["Content-Security-Policy"]
    return templates.TemplateResponse(
        request,
        template,
        {**context, "script_nonce": nonce},
        headers={
            **PAGE_HEADERS,
            "Content-Security-Policy": (
                f"{policy}; script-src 'self' 'nonce-{nonce}' 'unsafe-eval'"
            ),
        },
    )


@router.get("/", response_class=HTMLResponse)
async def landing_page(
    request: Request, signed_in: Annotated[bool, Depends(has_active_session)]
) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "landing.html", {"signed_in": signed_in}, headers=PAGE_HEADERS
    )


@router.get("/sign-in", response_class=HTMLResponse)
async def sign_in_page(request: Request, state: AppStateDependency) -> HTMLResponse:
    return interactive_page(
        request, "sign_in.html", google_enabled=bool(state.config.google_client_id)
    )


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, state: AppStateDependency) -> HTMLResponse:
    return interactive_page(
        request, "register.html", google_enabled=bool(state.config.google_client_id)
    )


@router.get("/invitations/accept", response_class=HTMLResponse)
async def invitation_page(request: Request) -> HTMLResponse:
    return interactive_page(request, "accept_invitation.html")


@router.get("/dashboard/view", response_class=HTMLResponse)
async def dashboard_page(
    request: Request, identity: IdentityDependency, role: CurrentRole
) -> HTMLResponse:
    return interactive_page(
        request,
        "dashboard.html",
        email=identity.email,
        is_owner=identity.is_owner,
        can_read_members=has_permission(identity, role, Permission.MEMBERS_READ),
        can_read_organization=has_permission(
            identity, role, Permission.ORGANIZATION_READ
        ),
        csrf=csrf_token(identity.token),
    )


@router.get("/dashboard/members", response_class=HTMLResponse)
async def member_fragment(
    request: Request, identity: MemberReader, session: SessionDependency
) -> HTMLResponse:
    members = (await session.exec(tenant_users(identity).order_by(col(User.id)))).all()
    return templates.TemplateResponse(
        request, "members.html", {"members": members}, headers=PAGE_HEADERS
    )


@router.post("/dashboard/invitations", status_code=201, response_class=HTMLResponse)
async def create_invitation(
    request: Request,
    identity: OwnerWriteIdentity,
    session: SessionDependency,
    email: Annotated[EmailStr, Form(max_length=320)],
    is_owner: Annotated[bool, Form()] = False,
) -> HTMLResponse:
    token = await issue_invitation(session, identity, email, is_owner)
    return templates.TemplateResponse(
        request,
        "invitation_created.html",
        {"invitation_path": f"/invitations/accept#{token}"},
        status_code=201,
        headers=PAGE_HEADERS,
    )


@router.post(
    "/invitations/accept",
    status_code=204,
    dependencies=[Depends(require_auth_request_header), Depends(require_json)],
)
async def redeem_invitation(
    request: Request, payload: InvitationAcceptance, session: SessionDependency
) -> Response:
    await accept_invitation(session, payload)
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    if request.headers.get("HX-Request") == "true":
        response.headers["HX-Redirect"] = "/sign-in"
    return response


@router.get("/dashboard/roles", response_class=HTMLResponse)
async def roles_page(
    request: Request, identity: OwnerIdentity, session: SessionDependency
) -> HTMLResponse:
    roles = await session.exec(
        assignable_roles(identity).order_by(col(Role.name), col(Role.id))
    )
    members = await session.exec(
        tenant_users(identity)
        .where(col(User.is_owner).is_(False))
        .order_by(col(User.email))
    )
    return interactive_page(
        request,
        "roles.html",
        roles=roles.all(),
        members=members.all(),
        permissions={
            Permission.ORGANIZATION_READ: "View organization profile",
            Permission.MEMBERS_READ: "View members",
        },
        csrf=csrf_token(identity.token),
    )


@router.get("/dashboard/account", response_class=HTMLResponse)
async def account_page(
    request: Request, identity: IdentityDependency, state: AppStateDependency
) -> HTMLResponse:
    return interactive_page(
        request,
        "account.html",
        email=identity.email,
        google_enabled=bool(state.config.google_client_id),
        google_linked=identity.google_linked,
        csrf=csrf_token(identity.token),
    )


@router.get("/dashboard/organization", response_class=HTMLResponse)
async def organization_page(
    request: Request,
    organization: CurrentOrganization,
    identity: IdentityDependency,
    role: CurrentRole,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "organization.html",
        {
            "organization": organization,
            "email": identity.email,
            "is_owner": identity.is_owner,
            "role_name": role.name if role else None,
            "can_read_members": has_permission(identity, role, Permission.MEMBERS_READ),
        },
        headers=PAGE_HEADERS,
    )
