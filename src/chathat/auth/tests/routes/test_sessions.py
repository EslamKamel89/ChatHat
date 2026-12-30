import asyncio
import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.engine import URL

from chathat.auth.models.session import AuthSession
from chathat.auth.services.authentication import session_digest
from chathat.core.settings.config import Config
from chathat.core.tests.database.support import (
    database_resources,
    disposable_database,
    migrate,
    scalar,
)
from chathat.main import create_app


COOKIE_NAME = "__Host-chathat_session"
REQUEST_HEADERS = {"X-ChatHat-Request": "1"}
CREDENTIALS = {
    "email": "Owner@example.com",
    "password": "fictional test password",
}
REGISTRATION = {**CREDENTIALS, "organization_name": "North Studio"}


@pytest.fixture
def migrated_url() -> Iterator[URL]:
    with disposable_database() as url:
        migrate(url, "head")
        yield url


@pytest.fixture
def client(migrated_url: URL) -> Iterator[TestClient]:
    config = Config(
        environment="test",
        database_url=SecretStr(migrated_url.render_as_string(hide_password=False)),
        google_client_id="",
        google_client_secret=SecretStr(""),
        google_redirect_uri="",
        google_oauth_cookie_key=SecretStr(""),
    )
    with TestClient(
        create_app(config=config), base_url="https://chathat.example"
    ) as browser:
        yield browser


def test_large_credential_requests_use_field_validation(client: TestClient) -> None:
    headers = {**REQUEST_HEADERS, "Content-Type": "application/json"}
    padded = " " * 8192 + json.dumps(REGISTRATION)
    response = client.post("/auth/register", content=padded, headers=headers)
    assert response.status_code == 201

    for path in ("/auth/register", "/auth/login", "/invitations/accept"):
        response = client.post(
            path, json={**CREDENTIALS, "password": "x" * 9000}, headers=headers
        )
        assert response.status_code == 422
        assert response.json() == {"detail": "Invalid account input"}
        assert response.headers["Cache-Control"] == "no-store"


def test_customer_credentials_require_json(client: TestClient) -> None:
    for path in ("/auth/register", "/auth/login", "/invitations/accept"):
        response = client.post(path, data=CREDENTIALS, headers=REQUEST_HEADERS)
        assert response.status_code == 415
        assert response.json() == {"detail": "JSON required"}


def test_register_and_login_issue_protected_session(client: TestClient) -> None:
    registered = client.post(
        "/auth/register", json=REGISTRATION, headers=REQUEST_HEADERS
    )
    assert registered.status_code == 201
    account = registered.json()
    assert account["email"] == "owner@example.com"
    assert account["is_owner"] is True

    original_token = client.cookies[COOKIE_NAME]
    logged_in = client.post("/auth/login", json=CREDENTIALS, headers=REQUEST_HEADERS)
    assert logged_in.status_code == 200

    session = logged_in.json()
    assert session["user_id"] == account["user_id"]
    assert session["organization_id"] == account["organization_id"]
    assert session["csrf_token"] != account["csrf_token"]
    assert "password_hash" not in session
    assert logged_in.headers["Cache-Control"] == "no-store"

    cookie = SimpleCookie()
    cookie.load(logged_in.headers["Set-Cookie"])
    issued = cookie[COOKIE_NAME]
    assert issued.value == client.cookies[COOKIE_NAME]
    assert issued.value != original_token
    assert issued["secure"]
    assert issued["httponly"]
    assert issued["samesite"].lower() == "lax"
    assert issued["path"] == "/"
    assert issued["domain"] == ""
    assert issued["max-age"] == "28800"

    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json() == session
    assert dashboard.headers["Cache-Control"] == "no-store"

    client.cookies.clear()
    client.cookies.set(COOKIE_NAME, original_token, domain="chathat.example", path="/")
    assert client.get("/dashboard").status_code == 401


@pytest.mark.parametrize(
    "credentials",
    [
        pytest.param(
            {**CREDENTIALS, "password": "wrong password"}, id="wrong-password"
        ),
        pytest.param(
            {**CREDENTIALS, "email": "unknown@example.com"}, id="unknown-email"
        ),
    ],
)
def test_invalid_credentials_return_generic_error(
    client: TestClient, credentials: dict[str, str]
) -> None:
    assert (
        client.post(
            "/auth/register", json=REGISTRATION, headers=REQUEST_HEADERS
        ).status_code
        == 201
    )
    client.cookies.clear()

    response = client.post("/auth/login", json=credentials, headers=REQUEST_HEADERS)

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}
    assert "Set-Cookie" not in response.headers
    assert client.get("/dashboard").status_code == 401


@pytest.mark.parametrize(
    "method,path", [("GET", "/dashboard"), ("POST", "/auth/logout")]
)
def test_protected_routes_require_a_session(
    client: TestClient, method: str, path: str
) -> None:
    assert client.request(method, path).status_code == 401


@pytest.mark.parametrize(
    "path,body",
    [
        ("/auth/register", REGISTRATION),
        ("/auth/login", CREDENTIALS),
    ],
)
def test_credential_posts_require_request_header(
    client: TestClient, path: str, body: dict[str, str]
) -> None:
    response = client.post(path, json=body)

    assert response.status_code == 403
    assert "Set-Cookie" not in response.headers


def test_logout_requires_csrf_and_revokes_session(client: TestClient) -> None:
    registered = client.post(
        "/auth/register", json=REGISTRATION, headers=REQUEST_HEADERS
    )
    assert registered.status_code == 201
    old_token = client.cookies[COOKIE_NAME]

    for headers in ({}, {"X-CSRF-Token": "incorrect"}):
        assert client.post("/auth/logout", headers=headers).status_code == 403
        assert client.get("/dashboard").status_code == 200

    logged_out = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": registered.json()["csrf_token"]},
    )
    assert logged_out.status_code == 204

    cookie = SimpleCookie()
    cookie.load(logged_out.headers["Set-Cookie"])
    cleared = cookie[COOKIE_NAME]
    assert cleared["max-age"] == "0"
    assert cleared["path"] == "/"
    assert cleared["secure"] and cleared["httponly"]
    assert cleared["samesite"].lower() == "lax"
    assert not cleared["domain"]
    assert client.get("/dashboard").status_code == 401

    client.cookies.set(COOKIE_NAME, old_token, domain="chathat.example", path="/")
    assert client.get("/dashboard").status_code == 401


def test_guest_dashboard_navigation(client: TestClient) -> None:
    html = {"Accept": "text/html,application/xhtml+xml"}
    for path in (
        "/dashboard",
        "/dashboard/view",
        "/dashboard/account",
        "/dashboard/roles",
        "/dashboard/organization",
    ):
        response = client.get(path, headers=html, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/sign-in"
        assert response.headers["cache-control"] == "no-store"

    client.cookies.set(COOKIE_NAME, "malformed", domain="chathat.example", path="/")
    page = client.get("/dashboard/view?next=https://example.org", headers=html)
    assert page.url.path == "/sign-in"
    assert page.status_code == 200
    assert 'hx-post="/auth/login"' in page.text


@pytest.mark.parametrize("cookie", [None, "malformed"])
def test_guest_requests_keep_unauthorized_response(
    client: TestClient, cookie: str | None
) -> None:
    if cookie:
        client.cookies.set(COOKIE_NAME, cookie, domain="chathat.example", path="/")

    html = {"Accept": "text/html"}
    fragment = client.get("/dashboard/members", headers={**html, "HX-Request": "true"})
    api = client.get("/dashboard/view", headers={"Accept": "application/json"})
    assert fragment.status_code == 401
    assert fragment.headers["hx-redirect"] == "/sign-in"
    assert fragment.headers["cache-control"] == "no-store"
    assert api.status_code == 401
    assert api.json() == {"detail": "Sign in required"}
    assert "hx-redirect" not in api.headers
    assert client.post("/dashboard/invitations", headers=html).status_code == 401
    assert client.get("/organizations/me", headers=html).status_code == 401


def test_expired_session_is_rejected_with_cookie_still_present(
    client: TestClient, migrated_url: URL
) -> None:
    registered = client.post(
        "/auth/register", json=REGISTRATION, headers=REQUEST_HEADERS
    )
    assert registered.status_code == 201
    token = client.cookies[COOKIE_NAME]
    assert client.get("/dashboard").status_code == 200

    async def expire_session() -> None:
        async with database_resources(migrated_url) as database:
            async with database.sessions.begin() as session:
                stored = await session.get(AuthSession, session_digest(token))
                assert stored is not None
                stored.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)

    asyncio.run(expire_session())

    assert client.cookies[COOKIE_NAME] == token
    assert client.get("/dashboard").status_code == 401
    expired = client.get(
        "/dashboard/view", headers={"Accept": "text/html"}, follow_redirects=False
    )
    assert expired.status_code == 303
    assert expired.headers["location"] == "/sign-in"
    for path in ("/dashboard/invitations", "/auth/logout"):
        fragment = client.post(path, headers={"HX-Request": "true"})
        assert fragment.status_code == 401
        assert fragment.headers["hx-redirect"] == "/sign-in"


def test_concurrent_registration_keeps_only_one_account(
    client: TestClient, migrated_url: URL
) -> None:
    start = Barrier(2, timeout=5)

    def register() -> int:
        start.wait()
        return client.post(
            "/auth/register", json=REGISTRATION, headers=REQUEST_HEADERS
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(register)
        second = workers.submit(register)
        assert sorted([first.result(), second.result()]) == [201, 409]

    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM organizations")) == 1
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM users")) == 1
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM auth_sessions")) == 1
