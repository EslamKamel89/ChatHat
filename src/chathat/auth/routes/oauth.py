from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from typing import Annotated

from authlib.integrations.base_client import OAuthError  # type: ignore[import-untyped]
from authlib.integrations.starlette_client import OAuth  # type: ignore[import-untyped]
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from httpx2 import HTTPError
from joserfc.errors import JoseError
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, delete
from starlette.middleware.sessions import SessionMiddleware

from chathat.auth.dependencies.identity import read_token, require_identity
from chathat.auth.dependencies.request import CsrfProtectedIdentity
from chathat.auth.models.google_flow import GoogleFlow
from chathat.auth.routes.sessions import set_session_cookie
from chathat.auth.services.authentication import (
    TOKEN_PATTERN,
    issue_session,
    revoke_session,
    session_digest,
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


# create_app directly calls this function with the FastAPI app it built
# and its validated Config. The function installs middleware and routes.
def install_google_oauth(app: FastAPI, config: Config) -> None:
    if not config.google_client_id:
        pr("Google OAuth settings absent", "auth.google.disabled")
        return
    secure = config.environment != "development"
    app.add_middleware(
        SessionMiddleware,
        secret_key=config.google_oauth_cookie_key.get_secret_value(),
        session_cookie="chathat_google_flow",
        max_age=FLOW_SECONDS,
        path="/auth/google",
        same_site="lax",
        https_only=secure,
    )
    oauth = OAuth()
    google = oauth.register(
        "google",
        client_id=config.google_client_id,
        client_secret=config.google_client_secret.get_secret_value(),
        server_metadata_url=GOOGLE_DISCOVERY,
        client_kwargs={"scope": "openid email", "code_challenge_method": "S256"},
    )
    router = APIRouter(prefix="/auth/google")

    # Both start handlers call this helper directly. They pass the incoming
    # request and the database session that FastAPI supplied to the handler.
    # The keyword-only inputs default to None. Sign-in supplies an
    # organization name. Linking supplies the current dashboard token.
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
        organization_name: Annotated[str, Query(min_length=1, max_length=200)],
    ) -> RedirectResponse:
        name = organization_name.strip()
        if not name:
            pr("Organization name is blank", "auth.google.start.rejected")
            raise HTTPException(422, "Organization name is required")
        return await start_flow(request, session, organization_name=name)

    @router.post("/link")
    async def start_link(
        request: Request,
        identity: CsrfProtectedIdentity,
        session: SessionDependency,
    ) -> Response:
        redirect = await start_flow(request, session, link_token=identity.token)
        return JSONResponse(
            {"authorization_url": redirect.headers["location"]},
            headers={"Cache-Control": "no-store"},
        )

    # Google redirects Maya's browser to GET /auth/google/callback.
    # FastAPI dispatches the request and injects the database session.
    @router.get("/callback")
    async def callback(
        request: Request,
        session: SessionDependency,
    ) -> Response:

        # Read the returned state. Require it to be present, to match
        # ChatHat's 43-character token format, and to equal the value
        # Starlette restored from this browser's temporary cookie.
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

        flow_kind = "link" if link_session_digest is not None else "sign_in"
        pr({"flow": flow_kind}, "auth.google.callback.state_consumed")
        try:
            token = await google.authorize_access_token(request)
        except (OAuthError, JoseError) as exc:
            pr(type(exc).__name__, "auth.google.exchange.rejected")
            raise HTTPException(400, "Google sign-in could not be verified") from None
        except HTTPError as exc:
            pr(type(exc).__name__, "auth.google.exchange.failed")
            raise HTTPException(502, "Google sign-in is unavailable") from None
        finally:
            request.session.clear()

        claims = token.get("userinfo")
        if claims is None:
            pr("Verified identity claims unavailable", "auth.google.callback.rejected")
            raise HTTPException(400, "Google did not return a verified identity")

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

        previous_token = read_token(request, secure)
        try:
            async with session.begin():
                if link_session_digest is not None:
                    if (
                        previous_token is None
                        or session_digest(previous_token) != link_session_digest
                    ):
                        pr("Linking session changed", "auth.google.link.rejected")
                        raise HTTPException(401, "Linking session changed")

                    identity = await require_identity(
                        request, request.app.state.resources, session
                    )
                    await link_google_account(
                        session, user_id=identity.user_id, subject=subject, email=email
                    )
                    new_token = None
                else:
                    assert organization_name is not None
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

        response = RedirectResponse(
            "/dashboard", status_code=303, headers={"Cache-Control": "no-store"}
        )
        if new_token is not None:
            set_session_cookie(response, new_token, secure)
        pr({"flow": flow_kind}, "auth.google.callback.succeeded")
        return response

    app.include_router(router)
    pr({"secure_cookie": secure}, "auth.google.enabled")
