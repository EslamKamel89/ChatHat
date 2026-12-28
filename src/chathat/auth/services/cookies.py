from fastapi import FastAPI, Request, Response
from starlette.middleware.sessions import SessionMiddleware

from chathat.auth.services.authentication import SESSION_LIFETIME, TOKEN_PATTERN
from chathat.core.settings.config import Config


def secure_cookies(config: Config) -> bool:
    return config.environment != "development"


def cookie_name(secure: bool) -> str:
    return "__Host-chathat_session" if secure else "chathat_session"


def read_token(request: Request, secure: bool) -> str | None:
    token = request.cookies.get(cookie_name(secure))
    return token if token and TOKEN_PATTERN.fullmatch(token) else None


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


def delete_session_cookie(response: Response, secure: bool) -> None:
    response.delete_cookie(
        key=cookie_name(secure),
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )


def install_google_flow_cookie(app: FastAPI, config: Config, max_age: int) -> None:
    app.add_middleware(
        SessionMiddleware,
        secret_key=config.google_oauth_cookie_key.get_secret_value(),
        session_cookie="chathat_google_flow",
        max_age=max_age,
        path="/auth/google",
        same_site="lax",
        https_only=secure_cookies(config),
    )
