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
from httpx2 import MockTransport, Request, Response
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


def start_sign_in(client: TestClient, name: str = "North Studio") -> str:
    response = client.get(
        "/auth/google/start",
        params={"organization_name": name},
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
