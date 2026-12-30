import asyncio
from base64 import urlsafe_b64encode
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from time import time
from urllib.parse import parse_qs, urlsplit

import pytest
from authlib.integrations.httpx_client import AsyncOAuth2Client
from fastapi.testclient import TestClient
from httpx2 import ConnectError, MockTransport, Request, Response
from joserfc import jwt
from joserfc.jwk import RSAKey
from pydantic import SecretStr
from sqlalchemy.engine import URL

from chathat.core.settings.config import Config
from chathat.core.tests.database.support import (
    disposable_database,
    execute,
    migrate,
    scalar,
)
from chathat.main import create_app


ISSUER = "https://accounts.google.com"
CLIENT_ID = "chathat-test"
APP_ORIGIN = "https://chathat.example"
CALLBACK = "/auth/google/callback"
FLOW_COOKIE = "chathat_google_flow"
SESSION_COOKIE = "__Host-chathat_session"
OWNER_EMAIL = "owner@example.com"
CREDENTIALS = {"email": OWNER_EMAIL, "password": "fictional test password"}
REQUEST_HEADERS = {"X-ChatHat-Request": "1"}
HTML_HEADERS = {"Accept": "text/html"}


@dataclass
class GoogleStub:
    key: RSAKey
    subject: str = "google-owner-123"
    email: str = OWNER_EMAIL
    email_verified: bool = True
    nonce: str = ""
    challenge: str = ""
    exchanges: int = 0

    def respond(self, request: Request) -> Response:
        path = request.url.path
        if path == "/.well-known/openid-configuration":
            return Response(
                200,
                json={
                    "issuer": ISSUER,
                    "authorization_endpoint": f"{ISSUER}/authorize",
                    "token_endpoint": f"{ISSUER}/token",
                    "jwks_uri": f"{ISSUER}/keys",
                    "id_token_signing_alg_values_supported": ["RS256"],
                },
            )
        if path == "/keys":
            return Response(200, json={"keys": [self.key.as_dict(private=False)]})
        if path == "/token":
            self.exchanges += 1
            verifier = parse_qs(request.content.decode())["code_verifier"][0]
            digest = sha256(verifier.encode("ascii")).digest()
            assert urlsafe_b64encode(digest).decode().rstrip("=") == self.challenge

            now = int(time())
            id_token = jwt.encode(
                {"alg": "RS256", "kid": "test-key"},
                {
                    "iss": ISSUER,
                    "aud": CLIENT_ID,
                    "sub": self.subject,
                    "iat": now,
                    "exp": now + 300,
                    "nonce": self.nonce,
                    "email": self.email,
                    "email_verified": self.email_verified,
                },
                self.key,
            )
            return Response(
                200,
                json={
                    "access_token": "stub-access-token",
                    "token_type": "Bearer",
                    "id_token": id_token,
                },
            )

        raise AssertionError(f"Unexpected Google request path: {path}")


@pytest.fixture(scope="module")
def signing_key() -> RSAKey:
    return RSAKey.generate_key(2048, parameters={"kid": "test-key"})


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch, signing_key: RSAKey) -> GoogleStub:
    stub = GoogleStub(key=signing_key)
    original_init = AsyncOAuth2Client.__init__

    def init(client: AsyncOAuth2Client, *args: object, **kwargs: object) -> None:
        kwargs["transport"] = MockTransport(stub.respond)
        original_init(client, *args, **kwargs)

    monkeypatch.setattr(AsyncOAuth2Client, "__init__", init)
    return stub


@pytest.fixture
def migrated_url() -> Iterator[URL]:
    with disposable_database() as url:
        migrate(url, "head")
        yield url


@pytest.fixture
def client(migrated_url: URL, google: GoogleStub) -> Iterator[TestClient]:
    config = Config(
        environment="test",
        database_url=SecretStr(migrated_url.render_as_string(hide_password=False)),
        google_client_id=CLIENT_ID,
        google_client_secret=SecretStr("stub-client-secret"),
        google_redirect_uri=f"{APP_ORIGIN}{CALLBACK}",
        google_oauth_cookie_key=SecretStr("test-flow-key-" * 3),
    )
    with TestClient(create_app(config=config), base_url=APP_ORIGIN) as browser:
        yield browser


def start_sign_in(client: TestClient, name: str | None = "North Studio") -> str:
    response = client.get(
        "/auth/google/start",
        params={"organization_name": name} if name is not None else {},
        follow_redirects=False,
    )
    assert response.status_code == 302
    return response.headers["location"]


def callback_params(location: str, google: GoogleStub) -> dict[str, str]:
    target = urlsplit(location)
    assert f"{target.scheme}://{target.netloc}{target.path}" == f"{ISSUER}/authorize"
    query = parse_qs(target.query)
    assert query["redirect_uri"] == [f"{APP_ORIGIN}{CALLBACK}"]
    assert set(query["scope"][0].split()) == {"openid", "email"}
    assert query["code_challenge_method"] == ["S256"]
    google.challenge = query["code_challenge"][0]
    google.nonce = query["nonce"][0]
    return {"state": query["state"][0], "code": "stub-code"}


def register_owner(client: TestClient) -> dict[str, object]:
    response = client.post(
        "/auth/register",
        headers=REQUEST_HEADERS,
        json={**CREDENTIALS, "organization_name": "North Studio"},
    )
    assert response.status_code == 201
    return response.json()


def test_google_provisions_owner_and_signs_in_again_by_subject(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    params = callback_params(start_sign_in(client), google)
    response = client.get(CALLBACK, params=params, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"
    assert SESSION_COOKIE in client.cookies

    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    first = dashboard.json()
    assert first["email"] == OWNER_EMAIL
    assert first["is_owner"] is True

    client.cookies.clear()
    google.email = "renamed@example.com"
    params = callback_params(start_sign_in(client, "Another Studio"), google)
    assert (
        client.get(CALLBACK, params=params, follow_redirects=False).status_code == 303
    )

    returned = client.get("/dashboard").json()
    assert returned["user_id"] == first["user_id"]
    assert returned["organization_id"] == first["organization_id"]
    assert returned["email"] == OWNER_EMAIL
    assert google.exchanges == 2
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM organizations")) == 1
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM users")) == 1


@pytest.mark.parametrize(
    ("failure", "expected_exchanges"),
    [
        pytest.param("state", 0, id="wrong-state"),
        pytest.param("expired", 0, id="expired-state"),
        pytest.param("nonce", 1, id="wrong-nonce"),
        pytest.param("unverified-email", 1, id="unverified-email"),
    ],
)
def test_google_rejects_invalid_callback(
    client: TestClient,
    google: GoogleStub,
    migrated_url: URL,
    failure: str,
    expected_exchanges: int,
) -> None:
    params = callback_params(start_sign_in(client), google)
    if failure == "state":
        params["state"] = "x" * 43
    elif failure == "expired":
        asyncio.run(
            execute(
                migrated_url,
                "UPDATE google_oauth_flows SET expires_at = now() - interval '1 minute'",
            )
        )
    elif failure == "nonce":
        google.nonce = "wrong-nonce"
    else:
        google.email_verified = False

    response = client.get(CALLBACK, params=params, follow_redirects=False)

    assert response.status_code == 400
    assert google.exchanges == expected_exchanges
    assert SESSION_COOKIE not in client.cookies
    assert client.get("/dashboard").status_code == 401
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM users")) == 0


def test_callback_cannot_reuse_consumed_state_with_original_cookie(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    params = callback_params(start_sign_in(client), google)
    original_flow_cookie = client.cookies[FLOW_COOKIE]
    assert (
        client.get(CALLBACK, params=params, follow_redirects=False).status_code == 303
    )

    client.cookies.clear()
    client.cookies.set(
        FLOW_COOKIE,
        original_flow_cookie,
        domain="chathat.example",
        path="/auth/google",
    )
    replay = client.get(CALLBACK, params=params, follow_redirects=False)

    assert replay.status_code == 400
    assert replay.json() == {"detail": "Expired or used Google sign-in state"}
    assert google.exchanges == 1
    assert SESSION_COOKIE not in client.cookies
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM auth_sessions")) == 1


def test_matching_email_requires_explicit_link(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    owner = register_owner(client)
    client.cookies.clear()

    params = callback_params(start_sign_in(client), google)
    collision = client.get(CALLBACK, params=params, follow_redirects=False)

    assert collision.status_code == 409
    assert client.get("/dashboard").status_code == 401
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM organizations")) == 1
    assert (
        asyncio.run(
            scalar(
                migrated_url, "SELECT count(*) FROM users WHERE google_sub IS NOT NULL"
            )
        )
        == 0
    )

    login = client.post("/auth/login", headers=REQUEST_HEADERS, json=CREDENTIALS)
    assert login.status_code == 200
    assert client.post("/auth/google/link").status_code == 403

    link = client.post(
        "/auth/google/link",
        headers={"X-CSRF-Token": login.json()["csrf_token"]},
    )
    assert link.status_code == 200
    params = callback_params(link.json()["authorization_url"], google)
    assert (
        client.get(CALLBACK, params=params, follow_redirects=False).status_code == 303
    )

    client.cookies.clear()
    params = callback_params(start_sign_in(client), google)
    assert (
        client.get(CALLBACK, params=params, follow_redirects=False).status_code == 303
    )
    signed_in = client.get("/dashboard").json()
    assert signed_in["user_id"] == owner["user_id"]
    assert signed_in["organization_id"] == owner["organization_id"]


def test_google_link_requires_original_dashboard_session(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    owner = register_owner(client)
    original_session = client.cookies[SESSION_COOKIE]
    link = client.post(
        "/auth/google/link",
        headers={"X-CSRF-Token": str(owner["csrf_token"])},
    )
    assert link.status_code == 200
    params = callback_params(link.json()["authorization_url"], google)

    login = client.post("/auth/login", headers=REQUEST_HEADERS, json=CREDENTIALS)
    assert login.status_code == 200
    replacement_session = client.cookies[SESSION_COOKIE]
    assert replacement_session != original_session

    response = client.get(CALLBACK, params=params, follow_redirects=False)

    assert response.status_code == 401
    assert response.json() == {"detail": "Linking session changed"}
    assert client.cookies[SESSION_COOKIE] == replacement_session
    assert (
        asyncio.run(
            scalar(
                migrated_url, "SELECT count(*) FROM users WHERE google_sub IS NOT NULL"
            )
        )
        == 0
    )


def test_google_pages_register_then_return(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    page = client.get("/register")
    assert 'hx-post="/auth/google/register"' in page.text
    assert 'hx-params="organization_name"' in page.text
    assert 'href="/auth/google/start"' in client.get("/sign-in").text
    form = {"organization_name": "  Northstar  "}
    assert client.post("/auth/google/register", data=form).status_code == 403
    for name in ("   ", "x" * 201):
        invalid = {"organization_name": name}
        start = client.get("/auth/google/start", params=invalid, headers=HTML_HEADERS)
        assert start.status_code == 422
        assert start.template.name == "error.html"
        assert "Invalid request" in start.text and 'href="/sign-in"' in start.text
        assert "x" * 201 not in start.text
        registration = client.post(
            "/auth/google/register", headers=REQUEST_HEADERS, data=invalid
        )
        assert registration.status_code == 422

    started = client.post(
        "/auth/google/register",
        headers={**REQUEST_HEADERS, "HX-Request": "true"},
        data=form,
    )
    assert started.status_code == 204
    assert started.headers["cache-control"] == "no-store"
    location = started.headers["HX-Redirect"]
    assert "Northstar" not in location
    page = client.get(
        CALLBACK, params=callback_params(location, google), headers=HTML_HEADERS
    )
    assert page.url.path == "/dashboard/view"
    assert OWNER_EMAIL in page.text
    assert (
        asyncio.run(scalar(migrated_url, "SELECT name FROM organizations"))
        == "Northstar"
    )
    first = client.get("/dashboard").json()
    assert first["is_owner"] is True
    client.cookies.clear()

    page = client.get(
        CALLBACK,
        params=callback_params(start_sign_in(client, name=None), google),
        headers=HTML_HEADERS,
    )
    assert page.url.path == "/dashboard/view"
    assert client.get("/dashboard").json()["user_id"] == first["user_id"]
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM organizations")) == 1


def test_google_browser_errors_do_not_create_accounts(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    params = callback_params(start_sign_in(client, name=None), google)
    unlinked = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert unlinked.url.path == "/sign-in"
    assert "isn’t linked" in unlinked.text
    assert 'href="/register"' in unlinked.text
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM organizations")) == 0

    params = callback_params(start_sign_in(client), google)
    canceled = client.get(
        CALLBACK,
        params={
            "state": params["state"],
            "error": "access_denied",
            "error_description": "private-provider-message",
        },
        headers=HTML_HEADERS,
    )
    assert "didn’t finish" in canceled.text
    assert "private-provider-message" not in canceled.text
    assert google.exchanges == 1
    assert client.get(CALLBACK, params=params).status_code == 400
    interrupted = client.get(
        CALLBACK, params=params, headers={**HTML_HEADERS, "HX-Request": "true"}
    )
    assert interrupted.status_code == 400
    assert interrupted.headers["hx-reswap"] == "none"
    assert params["state"] not in interrupted.text
    assert SESSION_COOKIE not in client.cookies

    register_owner(client)
    client.cookies.clear()
    conflict = client.get(
        CALLBACK,
        params=callback_params(start_sign_in(client), google),
        headers=HTML_HEADERS,
    )
    assert "original method" in conflict.text
    unknown = client.get("/sign-in?google_error=welcome")
    assert "Google sign-in didn’t finish" in unknown.text
    client.cookies.set("chathat_language", "ar")
    translated = client.get("/sign-in?google_error=conflict")
    assert "يوجد حساب بهذا البريد الإلكتروني" in translated.text
    assert "تسجيل الدخول باستخدام Google" in translated.text
    assert SESSION_COOKIE not in client.cookies
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM organizations")) == 1


def test_google_controls_hidden_without_configuration() -> None:
    config = Config(
        environment="test",
        database_url=None,
        google_client_id="",
        google_client_secret=SecretStr(""),
        google_redirect_uri="",
        google_oauth_cookie_key=SecretStr(""),
    )
    with TestClient(create_app(config=config)) as browser:
        for path in ("/register", "/sign-in?google_error=conflict"):
            page = browser.get(path)
            assert page.status_code == 200
            assert "/auth/google/" not in page.text
            assert "original method" not in page.text
            assert 'type="password"' in page.text
        assert browser.get("/auth/google/start").status_code == 404
        assert browser.post("/auth/google/register").status_code == 404


def test_google_outage_leaves_password_sign_in_available(
    client: TestClient, google: GoogleStub, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(request: Request) -> Response:
        raise ConnectError("private-network-detail", request=request)

    monkeypatch.setattr(google, "respond", unavailable)
    page = client.get("/auth/google/start", headers=HTML_HEADERS)
    assert page.url.path == "/sign-in"
    assert "Google sign-in is unavailable" in page.text
    assert 'hx-post="/auth/login"' in page.text
    assert "private-network-detail" not in page.text
    registration = client.post(
        "/auth/google/register",
        headers=REQUEST_HEADERS,
        data={"organization_name": "Northstar"},
    )
    assert registration.status_code == 502
    assert "HX-Redirect" not in registration.headers
    assert SESSION_COOKIE not in client.cookies


def test_settings_link_and_return_to_same_account(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    settings = "/dashboard/account"
    assert client.get(settings).status_code == 401
    assert client.post("/auth/google/link").status_code == 401
    owner = register_owner(client)
    original = client.cookies[SESSION_COOKIE]
    assert f'href="{settings}"' in client.get("/dashboard/view").text
    page = client.get(settings)
    assert page.headers["cache-control"] == "no-store"
    assert OWNER_EMAIL in page.text
    assert "Not connected" in page.text
    assert 'hx-post="/auth/google/link"' in page.text
    assert owner["csrf_token"] in page.text
    assert (
        client.post(
            "/auth/google/link",
            headers={"HX-Request": "true", "X-CSRF-Token": "invalid"},
        ).status_code
        == 403
    )

    headers = {"HX-Request": "true", "X-CSRF-Token": str(owner["csrf_token"])}
    start = client.post("/auth/google/link", headers=headers)
    assert start.status_code == 204
    assert start.headers["cache-control"] == "no-store"
    params = callback_params(start.headers["HX-Redirect"], google)
    linked = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert linked.url.path == settings
    assert "Connected" in linked.text
    assert "/auth/google/link" not in linked.text
    assert google.subject not in linked.text
    assert client.cookies[SESSION_COOKIE] == original
    assert asyncio.run(scalar(migrated_url, "SELECT count(*) FROM auth_sessions")) == 1
    assert client.get(CALLBACK, params=params).status_code == 400

    assert client.post("/auth/logout", headers=headers).status_code == 204
    params = callback_params(start_sign_in(client, name=None), google)
    assert (
        client.get(CALLBACK, params=params, follow_redirects=False).status_code == 303
    )
    assert client.get("/dashboard").json()["user_id"] == owner["user_id"]


@pytest.mark.parametrize(
    ("failure", "message", "expected_exchanges"),
    [
        ("cancel", "didn’t finish", 0),
        ("mismatch", "emails match", 1),
        ("session", "session changed", 0),
    ],
)
def test_settings_link_failures_preserve_account(
    client: TestClient,
    google: GoogleStub,
    migrated_url: URL,
    failure: str,
    message: str,
    expected_exchanges: int,
) -> None:
    owner = register_owner(client)
    original = client.cookies[SESSION_COOKIE]
    headers = {"HX-Request": "true", "X-CSRF-Token": str(owner["csrf_token"])}
    google.email = "different@example.com"
    link = client.post("/auth/google/link", headers=headers)
    params = callback_params(link.headers["HX-Redirect"], google)
    if failure == "cancel":
        params = {"state": params["state"], "error": "access_denied"}
    elif failure == "session":
        assert client.post("/auth/logout", headers=headers).status_code == 204

    page = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert message in " ".join(page.text.split())
    assert google.email not in page.text
    if failure == "session":
        assert page.url.path == "/sign-in"
        assert SESSION_COOKIE not in client.cookies
    else:
        assert page.url.path == "/dashboard/account"
        assert "Not connected" in page.text
        assert client.cookies[SESSION_COOKIE] == original
    assert google.exchanges == expected_exchanges
    linked = "SELECT count(*) FROM users WHERE google_sub IS NOT NULL"
    assert asyncio.run(scalar(migrated_url, linked)) == 0


def test_google_subject_cannot_move_between_workspaces(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    google.email = "other@example.com"
    params = callback_params(start_sign_in(client, "Other workspace"), google)
    assert (
        client.get(CALLBACK, params=params, follow_redirects=False).status_code == 303
    )
    first = client.get("/dashboard").json()
    client.cookies.clear()

    owner = register_owner(client)
    assert owner["organization_id"] != first["organization_id"]
    # Even a newly verified matching email cannot transfer an existing Google subject.
    google.email = OWNER_EMAIL
    start = client.post(
        "/auth/google/link",
        headers={"HX-Request": "true", "X-CSRF-Token": str(owner["csrf_token"])},
    )
    page = client.get(
        CALLBACK,
        params=callback_params(start.headers["HX-Redirect"], google),
        headers=HTML_HEADERS,
    )
    assert page.url.path == "/dashboard/account"
    assert "Not connected" in page.text
    assert "other@example.com" not in page.text
    assert client.get("/dashboard").json()["user_id"] == owner["user_id"]
    assert (
        asyncio.run(
            scalar(migrated_url, "SELECT id FROM users WHERE google_sub IS NOT NULL")
        )
        == first["user_id"]
    )


def test_member_google_link_and_sign_in_preserve_workspace_access(
    client: TestClient, google: GoogleStub, migrated_url: URL
) -> None:
    owner = register_owner(client)
    asyncio.run(
        execute(
            migrated_url,
            "INSERT INTO users (organization_id, email, password_hash, is_owner) "
            "SELECT organization_id, 'member@example.com', password_hash, false "
            "FROM users WHERE email = 'owner@example.com'",
        )
    )
    google.email = "member@example.com"
    login = client.post(
        "/auth/login",
        headers=REQUEST_HEADERS,
        json={**CREDENTIALS, "email": google.email},
    )
    assert login.status_code == 200
    member = login.json()
    headers = {"HX-Request": "true", "X-CSRF-Token": member["csrf_token"]}
    start = client.post("/auth/google/link", headers=headers)
    assert start.status_code == 204
    params = callback_params(start.headers["HX-Redirect"], google)
    settings = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert settings.url.path == "/dashboard/account"
    assert "Connected" in settings.text
    assert client.post("/auth/logout", headers=headers).status_code == 204

    params = callback_params(start_sign_in(client, name=None), google)
    page = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert page.url.path == "/dashboard/view"
    returned = client.get("/dashboard").json()
    assert returned["user_id"] == member["user_id"]
    assert returned["organization_id"] == owner["organization_id"]
    assert returned["is_owner"] is False
    for path in ("/dashboard/organization", "/dashboard/roles", "/dashboard/members"):
        assert path not in page.text
        assert client.get(path).status_code == 403


def test_link_exchange_outage_consumes_state_and_allows_retry(
    client: TestClient, google: GoogleStub, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = register_owner(client)
    original = client.cookies[SESSION_COOKIE]
    headers = {"HX-Request": "true", "X-CSRF-Token": str(owner["csrf_token"])}
    start = client.post("/auth/google/link", headers=headers)
    params = callback_params(start.headers["HX-Redirect"], google)

    def unavailable(request: Request) -> Response:
        raise ConnectError("private-provider-detail", request=request)

    with monkeypatch.context() as patch:
        patch.setattr(google, "respond", unavailable)
        page = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert page.url.path == "/dashboard/account"
    assert "Google is unavailable" in page.text
    assert "private-provider-detail" not in page.text
    assert "Not connected" in page.text
    assert client.cookies[SESSION_COOKIE] == original
    assert client.get(CALLBACK, params=params).status_code == 400

    retry = client.post("/auth/google/link", headers=headers)
    params = callback_params(retry.headers["HX-Redirect"], google)
    linked = client.get(CALLBACK, params=params, headers=HTML_HEADERS)
    assert "Connected" in linked.text
    assert client.cookies[SESSION_COOKIE] == original
