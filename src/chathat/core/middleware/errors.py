from collections.abc import Mapping
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException
from starlette.middleware.errors import ServerErrorMiddleware

from chathat.auth.dependencies.identity import SignInRequired
from chathat.auth.routes import sessions
from chathat.core.utils.debug import pr
from chathat.organizations.routes import dashboard
from chathat.staff.dependencies.identity import StaffAccessDenied, StaffFailure
from chathat.staff.routes import access

templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")
NO_STORE = {"Cache-Control": "no-store"}
ACCOUNT_INPUT_ENDPOINTS = (
    sessions.register,
    sessions.login,
    dashboard.redeem_invitation,
)


def is_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def wants_page(request: Request) -> bool:
    if "text/html" not in request.headers.get("accept", ""):
        return False
    # JSON endpoints keep their API responses even when the client accepts HTML.
    path = request.url.path
    if path in ("/health", "/openapi.json", "/auth/google/link") or path.startswith(
        "/organizations/"
    ):
        return False
    endpoint = request.scope.get("endpoint")
    return endpoint is not sessions.logout and endpoint not in ACCOUNT_INPUT_ENDPOINTS


def error_page(
    request: Request,
    status: int,
    *,
    staff_reason: str = "",
    headers: Mapping[str, str] | None = None,
) -> Response:
    path = request.url.path
    translate = request.state.translate
    if staff_reason == "invalid" and request.scope.get("endpoint") is access.logout:
        recovery, label = "/staff", translate("staff.home")
    elif path == "/staff" or path.startswith("/staff/"):
        recovery, label = "/staff/login", translate("staff.login")
    elif path == "/dashboard" or path.startswith("/dashboard/"):
        recovery, label = "/dashboard/view", translate("page_error.dashboard")
    elif path.startswith("/auth/google/"):
        recovery, label = "/sign-in", translate("common.sign_in")
    else:
        recovery, label = "/", translate("page_error.home")
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "status": status,
            "heading": translate(
                f"page_error.{status}", translate("page_error.default")
            ),
            "staff_reason": staff_reason,
            "recovery": recovery,
            "recovery_label": label,
            "reload_url": recovery if request.method != "GET" else None,
        },
        status_code=status,
        headers={**(headers or {}), **dashboard.PAGE_HEADERS},
    )


def inline_error(
    request: Request, status: int, detail: object = None, *, staff_reason: str = ""
) -> Response:
    translate = request.state.translate
    if staff_reason:
        message = translate(f"staff.{staff_reason}")
    else:
        fallback = translate("errors.invalid" if status == 422 else "errors.failed")
        message = (
            translate(f"errors.{detail}", fallback)
            if isinstance(detail, str)
            else fallback
        )
    return JSONResponse(
        {"detail": message},
        status_code=status,
        headers={**NO_STORE, "HX-Reswap": "none"},
    )


def sign_in_response(
    request: Request, destination: str, status: int
) -> Response | None:
    if is_htmx(request):
        return Response(
            status_code=status, headers={**NO_STORE, "HX-Redirect": destination}
        )
    if request.method == "GET" and wants_page(request):
        return RedirectResponse(destination, status_code=303, headers=NO_STORE)
    return None


def staff_error(request: Request, reason: StaffFailure) -> Response:
    if reason == "expired":
        redirect = sign_in_response(request, "/staff/login", 403)
        if redirect is not None:
            return redirect
    if is_htmx(request):
        if reason == "forbidden":
            return inline_error(request, 403, "Permission required")
        status = 401 if reason == "login_failed" else 403
        return inline_error(request, status, staff_reason=reason)
    if reason == "login_failed":
        return access.render_login(request, failed=True)
    return error_page(request, 403, staff_reason=reason)


async def server_error(request: Request, exc: Exception) -> Response:
    pr(type(exc).__name__, "request.failed")
    if is_htmx(request):
        return inline_error(request, 500)
    if wants_page(request):
        return error_page(request, 500)
    return JSONResponse(
        {"detail": "Internal Server Error"}, status_code=500, headers=NO_STORE
    )


def install_error_handlers(app: FastAPI) -> None:
    # Starlette's debug handler would otherwise send a traceback to the browser.
    if app.debug:
        app.add_middleware(ServerErrorMiddleware, handler=server_error)
    else:
        app.add_exception_handler(Exception, server_error)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> Response:
        if isinstance(exc, SignInRequired):
            redirect = sign_in_response(request, "/sign-in", exc.status_code)
            if redirect is not None:
                return redirect
        if exc.status_code >= 400:
            if is_htmx(request):
                return inline_error(request, exc.status_code, exc.detail)
            if wants_page(request):
                return error_page(request, exc.status_code, headers=exc.headers)
        return await http_exception_handler(request, exc)

    @app.exception_handler(StaffAccessDenied)
    async def staff_access_denied(request: Request, exc: StaffAccessDenied) -> Response:
        return staff_error(request, exc.reason)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, exc: RequestValidationError
    ) -> Response:
        # Never echo submitted credentials or tokens in validation errors.
        endpoint = request.scope.get("endpoint")
        if endpoint is access.login:
            return staff_error(request, "login_failed")
        if endpoint is access.logout:
            return staff_error(request, "invalid")
        if is_htmx(request):
            return inline_error(request, 422)
        if endpoint in ACCOUNT_INPUT_ENDPOINTS:
            return JSONResponse(
                status_code=422,
                content={"detail": "Invalid account input"},
                headers=NO_STORE,
            )
        if wants_page(request):
            return error_page(request, 422)
        return await request_validation_exception_handler(request, exc)
