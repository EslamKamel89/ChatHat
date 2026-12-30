from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from typing import Annotated

from authlib.integrations.base_client import OAuthError  # type: ignore[import-untyped]
from authlib.integrations.starlette_client import OAuth  # type: ignore[import-untyped]
from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from httpx2 import HTTPError
from joserfc.errors import JoseError
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, delete
from sqlmodel.ext.asyncio.session import AsyncSession

from chathat.auth.dependencies.identity import require_identity
from chathat.auth.dependencies.request import (
    CsrfProtectedIdentity,
    require_auth_request_header,
)
from chathat.auth.models.google_flow import GoogleFlow
from chathat.auth.services.authentication import (
    TOKEN_PATTERN,
    issue_session,
    revoke_session,
    session_digest,
)
from chathat.auth.services.cookies import (
    install_google_flow_cookie,
    read_token,
    secure_cookies,
    set_session_cookie,
)
from chathat.auth.services.google_accounts import (
    link_google_account,
    resolve_google_account,
)
from chathat.core.dependencies.database import SessionDependency
from chathat.core.settings.config import Config
from chathat.core.utils.debug import pr

FLOW_SECONDS = 600
# Authlib reads this discovery document to find Google's authorization
# and token endpoints and the keys used to verify ID tokens.
GOOGLE_DISCOVERY = "https://accounts.google.com/.well-known/openid-configuration"


def install_google_oauth(app: FastAPI, config: Config) -> None:
    if not config.google_client_id:
        pr("Google OAuth settings absent", "auth.google.disabled")
        return
    secure = secure_cookies(config)
    install_google_flow_cookie(app, config, FLOW_SECONDS)
    oauth = OAuth()
    google = oauth.register(
        "google",
        client_id=config.google_client_id,
        client_secret=config.google_client_secret.get_secret_value(),
        server_metadata_url=GOOGLE_DISCOVERY,
        client_kwargs={"scope": "openid email", "code_challenge_method": "S256"},
    )
    router = APIRouter(prefix="/auth/google")

    # Registration supplies a workspace name, linking supplies a session
    # token, and returning users need neither.
    async def start_flow(
        request: Request,
        session: SessionDependency,
        *,
        organization_name: str | None = None,
        link_token: str | None = None,
    ) -> RedirectResponse:
        now = datetime.now(timezone.utc)
        state = token_urlsafe(32)
        request.session.clear()

        # Authlib prepares the redirect to Google and stores its temporary
        # flow data in request.session. The nonce is a separate random
        # value Authlib will check against the returned ID token.
        try:
            redirect = await google.authorize_redirect(
                request,
                config.google_redirect_uri,
                state=state,
                nonce=token_urlsafe(32),
            )
        except (OAuthError, HTTPError) as exc:
            pr(type(exc).__name__, "auth.google.start.failed")
            raise HTTPException(502, "Google sign-in is unavailable") from None
        request.session["chathat_flow_state"] = state
        session.add(
            GoogleFlow(
                state_digest=session_digest(state),
                expires_at=now + timedelta(seconds=FLOW_SECONDS),
                organization_name=organization_name,
                link_session_digest=session_digest(link_token) if link_token else None,
            )
        )
        await session.exec(delete(GoogleFlow).where(col(GoogleFlow.expires_at) <= now))
        await session.commit()
        redirect.headers["Cache-Control"] = "no-store"
        pr(
            {"flow": "link" if link_token is not None else "sign_in"},
            "auth.google.start.succeeded",
        )
        return redirect

    @router.get("/start")
    async def start_sign_in(
        request: Request,
        session: SessionDependency,
        organization_name: Annotated[
            str | None, Query(min_length=1, max_length=200)
        ] = None,
    ) -> RedirectResponse:
        # A missing name means sign-in only. A supplied name permits registration.
        if organization_name is not None:
            organization_name = clean_organization_name(organization_name)
        try:
            return await start_flow(
                request, session, organization_name=organization_name
            )
        except HTTPException as exc:
            return browser_error(request, exc)

    @router.post("/register", dependencies=[Depends(require_auth_request_header)])
    async def start_registration(
        request: Request,
        session: SessionDependency,
        organization_name: Annotated[str, Form(max_length=200)],
    ) -> Response:
        redirect = await start_flow(
            request,
            session,
            organization_name=clean_organization_name(organization_name),
        )
        return htmx_redirect(redirect)

    @router.post("/link")
    async def start_link(
        request: Request,
        identity: CsrfProtectedIdentity,
        session: SessionDependency,
    ) -> Response:
        redirect = await start_flow(request, session, link_token=identity.token)
        if request.headers.get("HX-Request") == "true":
            return htmx_redirect(redirect)
        return JSONResponse(
            {"authorization_url": redirect.headers["location"]},
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/callback")
    async def callback(
        request: Request,
        session: SessionDependency,
    ) -> Response:
        link_session_digest = None
        try:
            organization_name, link_session_digest = await consume_flow(
                request, session
            )
            return await complete_flow(
                request, session, organization_name, link_session_digest
            )
        except HTTPException as exc:
            return browser_error(request, exc, linking=link_session_digest is not None)

    async def complete_flow(
        request: Request,
        session: SessionDependency,
        organization_name: str | None,
        link_session_digest: str | None,
    ) -> Response:
        linking = link_session_digest is not None
        flow_kind = "link" if linking else "sign_in"
        pr({"flow": flow_kind}, "auth.google.callback.state_consumed")
        previous_token = read_token(request, secure)
        subject, email = await exchange_code(
            request, previous_token, link_session_digest
        )

        try:
            async with session.begin():
                if linking:
                    identity = await require_identity(
                        request, request.app.state.resources, session
                    )
                    await link_google_account(
                        session, user_id=identity.user_id, subject=subject, email=email
                    )
                    new_token = None
                else:
                    user_id = await resolve_google_account(
                        session,
                        subject=subject,
                        email=email,
                        organization_name=organization_name,
                    )
                    if previous_token is not None:
                        await revoke_session(session, previous_token)
                    new_token = issue_session(session, user_id)
        except IntegrityError as exc:
            cause = getattr(exc.orig, "__cause__", None)
            if getattr(cause, "constraint_name", None) == "uq_users_google_sub":
                pr("Google identity already linked", "auth.google.link.conflict")
                raise HTTPException(409, "Google identity is already linked") from None
            raise

        destination = "/dashboard"
        if linking and "text/html" in request.headers.get("accept", ""):
            destination = "/dashboard/account"
        response = RedirectResponse(
            destination, status_code=303, headers={"Cache-Control": "no-store"}
        )
        if new_token is not None:
            set_session_cookie(response, new_token, secure)
        pr({"flow": flow_kind}, "auth.google.callback.succeeded")
        return response

    async def exchange_code(
        request: Request, previous_token: str | None, link_session_digest: str | None
    ) -> tuple[str, str]:
        """Verify the linking session and Google response before any account changes."""
        try:
            if link_session_digest is not None and (
                previous_token is None
                or session_digest(previous_token) != link_session_digest
            ):
                pr("Linking session changed", "auth.google.link.rejected")
                raise HTTPException(401, "Linking session changed")
            if "error" in request.query_params or not request.query_params.get("code"):
                raise HTTPException(400, "Google sign-in was not completed")
            token = await google.authorize_access_token(request)
        except (OAuthError, JoseError) as exc:
            pr(type(exc).__name__, "auth.google.exchange.rejected")
            raise HTTPException(400, "Google sign-in could not be verified") from None
        except HTTPError as exc:
            pr(type(exc).__name__, "auth.google.exchange.failed")
            raise HTTPException(502, "Google sign-in is unavailable") from None
        finally:
            request.session.clear()

        claims = token.get("userinfo") or {}
        subject = claims.get("sub")
        email = claims.get("email")
        if (
            not isinstance(subject, str)
            or not 1 <= len(subject) <= 255
            or not isinstance(email, str)
            or not email
            or claims.get("email_verified") is not True
        ):
            pr("Verified identity claims unavailable", "auth.google.callback.rejected")
            raise HTTPException(400, "Google did not return a verified identity")

        email = email.strip().lower()
        if not email or len(email) > 320:
            pr(
                "Email claim is invalid after normalization",
                "auth.google.callback.rejected",
            )
            raise HTTPException(400, "Invalid Google email")
        return subject, email

    app.include_router(router)
    pr({"secure_cookie": secure}, "auth.google.enabled")


def clean_organization_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise HTTPException(422, "Organization name is required")
    return name


def htmx_redirect(redirect: RedirectResponse) -> Response:
    return Response(
        status_code=204,
        headers={
            "HX-Redirect": redirect.headers["location"],
            "Cache-Control": "no-store",
        },
    )


def browser_error(
    request: Request, exc: HTTPException, *, linking: bool = False
) -> RedirectResponse:
    is_htmx = request.headers.get("HX-Request") == "true"
    accepts_html = "text/html" in request.headers.get("accept", "")
    if is_htmx or not accepts_html:
        raise exc
    reason = {
        401: "session",
        404: "unlinked",
        409: "conflict",
        502: "unavailable",
    }.get(exc.status_code, "retry")
    destination = (
        "/dashboard/account" if linking and exc.status_code != 401 else "/sign-in"
    )
    return RedirectResponse(
        f"{destination}?google_error={reason}",
        status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


async def consume_flow(
    request: Request, session: AsyncSession
) -> tuple[str | None, str | None]:
    """Consume this browser's state once, before exchanging the authorization code."""
    state = request.query_params.get("state")
    if (
        not state
        or not TOKEN_PATTERN.fullmatch(state)
        or state != request.session.get("chathat_flow_state")
    ):
        pr(
            "Missing, malformed, or mismatched state",
            "auth.google.callback.rejected",
        )
        raise HTTPException(400, "Invalid Google sign-in state")

    async with session.begin():
        result = await session.exec(
            delete(GoogleFlow)
            .where(
                col(GoogleFlow.state_digest) == session_digest(state),
                col(GoogleFlow.expires_at) > datetime.now(timezone.utc),
            )
            .returning(
                col(GoogleFlow.organization_name),
                col(GoogleFlow.link_session_digest),
            )
        )
        flow = result.one_or_none()
        if flow is None:
            pr(
                "State expired or was already consumed",
                "auth.google.callback.rejected",
            )
            raise HTTPException(400, "Expired or used Google sign-in state")
        organization_name, link_session_digest = flow
        return organization_name, link_session_digest
