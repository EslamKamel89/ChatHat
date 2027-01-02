import re

from fastapi import APIRouter, Request, Response
from sqlmodel import col, select

from chathat.core.dependencies.database import SessionDependency
from chathat.core.utils.debug import pr
from chathat.organizations.models.organization import Organization
from chathat.staff.dependencies.identity import (
    StaffAccessDenied,
    StaffIdentityDependency,
)
from chathat.staff.models.access import PermissionCode
from chathat.staff.routes.access import PAGE_HEADERS, templates

router = APIRouter(prefix="/staff")
PAGE_SIZE = 20


@router.get("/organizations")
async def organizations(
    request: Request, identity: StaffIdentityDependency, session: SessionDependency
) -> Response:
    if not identity.has_permission(PermissionCode.DIRECTORY_VIEW):
        pr("forbidden", "staff.directory.rejected")
        raise StaffAccessDenied("forbidden")

    pages = request.query_params.getlist("page") or ["1"]
    if len(pages) != 1 or not re.fullmatch(r"[1-9][0-9]{0,8}", pages[0]):
        return templates.TemplateResponse(
            request,
            "organizations.html",
            {"show_directory": True, "organizations": [], "page": None},
            status_code=400,
            headers=PAGE_HEADERS,
        )

    page = int(pages[0])
    query = (
        select(Organization.id, Organization.name)
        .order_by(col(Organization.id))
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE + 1)
    )
    rows = (await session.exec(query)).all()
    return templates.TemplateResponse(
        request,
        "organizations.html",
        {
            "show_directory": True,
            "organizations": rows[:PAGE_SIZE],
            "page": page,
            "has_next": len(rows) > PAGE_SIZE,
        },
        headers=PAGE_HEADERS,
    )
