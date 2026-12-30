import asyncio
import json
import re
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
from html import unescape
from threading import Barrier

import asyncpg
import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import SecretStr
from sqlalchemy.engine import URL

from chathat.core.settings.config import Config
from chathat.core.tests.database.support import (
    disposable_database,
    migrate,
    scalar,
    target_connection,
)
from chathat.main import create_app

DASHBOARD = "/dashboard/view"
INVITATIONS = "/dashboard/invitations"
ACCEPT = "/invitations/accept"
MEMBERS = "/dashboard/members"
PASSWORD = "fictional-dashboard-password"
AUTH_HEADERS = {"X-ChatHat-Request": "1"}


@dataclass(frozen=True)
class Owner:
    client: TestClient
    organization_id: int
    user_id: int
    csrf_token: str


@dataclass(frozen=True)
class Dashboard:
    url: URL
    owner: Owner
    browser: Callable[[], TestClient]


def register_owner(client: TestClient, email: str, organization: str) -> Owner:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD, "organization_name": organization},
        headers=AUTH_HEADERS,
    )
    assert response.status_code == 201, response.text
    assert "HX-Redirect" not in response.headers
    account = response.json()
    return Owner(
        client, account["organization_id"], account["user_id"], account["csrf_token"]
    )


@pytest.fixture
def dashboard() -> Iterator[Dashboard]:
    with disposable_database() as url, ExitStack() as stack:
        migrate(url, "head")
        config = Config(
            environment="test",
            database_url=SecretStr(url.render_as_string(hide_password=False)),
            google_client_id="",
            google_client_secret=SecretStr(""),
            google_redirect_uri="",
            google_oauth_cookie_key=SecretStr(""),
        )

        def browser() -> TestClient:
            return stack.enter_context(
                TestClient(create_app(config=config), base_url="https://chathat.test")
            )

        owner = register_owner(browser(), "owner@example.com", "North")
        yield Dashboard(url, owner, browser)


def create_invitation(owner: Owner, email: str, *, is_owner: bool = False) -> str:
    response = owner.client.post(
        INVITATIONS,
        headers={"HX-Request": "true", "X-CSRF-Token": owner.csrf_token},
        data={"email": email, "is_owner": str(is_owner).lower()},
    )
    assert response.status_code == 201, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"].startswith("text/html")
    assert "<html" not in response.text
    link = re.search(r'value="/invitations/accept#([A-Za-z0-9_-]{43})"', response.text)
    assert link is not None
    return link.group(1)


def redeem(client: TestClient, token: str) -> Response:
    return client.post(
        ACCEPT, json={"token": token, "password": PASSWORD}, headers=AUTH_HEADERS
    )


def login(client: TestClient, email: str) -> dict[str, object]:
    response = client.post(
        "/auth/login", json={"email": email, "password": PASSWORD}, headers=AUTH_HEADERS
    )
    assert response.status_code == 200, response.text
    return response.json()


async def invitation_state(url: URL, email: str) -> asyncpg.Record:
    async with target_connection(url) as connection:
        row = await connection.fetchrow(
            "SELECT id, organization_id, invited_by_user_id, token_digest, is_owner, "
            "accepted_at, expires_at > now() AS active FROM invitations WHERE email = $1",
            email,
        )
    assert row is not None
    return row


async def invitation_events(url: URL, invitation_id: int) -> list[asyncpg.Record]:
    async with target_connection(url) as connection:
        return await connection.fetch(
            "SELECT action, organization_id, actor_user_id, details::text AS details "
            "FROM audit_events WHERE target_kind = 'invitation' AND target_id = $1 "
            "ORDER BY id",
            str(invitation_id),
        )


@pytest.mark.parametrize("is_owner", [False, True], ids=["member", "owner"])
def test_invitation_creates_account_in_issuing_organization(
    dashboard: Dashboard, is_owner: bool
) -> None:
    owner = dashboard.owner
    token = create_invitation(owner, "Invitee@EXAMPLE.COM", is_owner=is_owner)
    pending = asyncio.run(invitation_state(dashboard.url, "invitee@example.com"))
    assert pending["organization_id"] == owner.organization_id
    assert pending["invited_by_user_id"] == owner.user_id
    assert pending["token_digest"] == sha256(token.encode("ascii")).hexdigest()
    assert pending["is_owner"] is is_owner
    assert pending["accepted_at"] is None and pending["active"]
    issued = asyncio.run(invitation_events(dashboard.url, pending["id"]))
    assert [row["action"] for row in issued] == ["invitation.created"]
    assert issued[0]["actor_user_id"] == owner.user_id

    recipient = dashboard.browser()
    accepted = redeem(recipient, token)
    assert accepted.status_code == 204
    assert "set-cookie" not in accepted.headers
    assert recipient.get(DASHBOARD).status_code == 401
    assert redeem(recipient, token).status_code == 404

    account = login(recipient, "invitee@example.com")
    assert account["organization_id"] == owner.organization_id
    assert account["is_owner"] is is_owner
    accepted_row = asyncio.run(invitation_state(dashboard.url, "invitee@example.com"))
    assert accepted_row["accepted_at"] is not None
    events = asyncio.run(invitation_events(dashboard.url, pending["id"]))
    assert [row["action"] for row in events] == [
        "invitation.created",
        "invitation.accepted",
    ]
    assert [row["actor_user_id"] for row in events] == [
        owner.user_id,
        account["user_id"],
    ]
    assert all(row["organization_id"] == owner.organization_id for row in events)
    assert all(json.loads(row["details"]) == {"is_owner": is_owner} for row in events)


def test_expired_invitation_leaves_no_account_or_acceptance_event(
    dashboard: Dashboard,
) -> None:
    email = "expired@example.com"
    token = create_invitation(dashboard.owner, email)

    async def expire() -> None:
        async with target_connection(dashboard.url) as connection:
            await connection.execute(
                "UPDATE invitations SET expires_at = now() - interval '1 minute' "
                "WHERE email = $1",
                email,
            )

    asyncio.run(expire())
    recipient = dashboard.browser()
    assert redeem(recipient, token).status_code == 404
    assert (
        recipient.post(
            "/auth/login",
            json={"email": email, "password": PASSWORD},
            headers=AUTH_HEADERS,
        ).status_code
        == 401
    )
    invitation = asyncio.run(invitation_state(dashboard.url, email))
    assert invitation["accepted_at"] is None
    events = asyncio.run(invitation_events(dashboard.url, invitation["id"]))
    assert [row["action"] for row in events] == ["invitation.created"]


def test_invitation_cannot_move_or_replace_an_existing_account(
    dashboard: Dashboard,
) -> None:
    email = "other@example.com"
    other = register_owner(dashboard.browser(), email, "South")
    token = create_invitation(dashboard.owner, email, is_owner=True)

    response = dashboard.browser().post(
        ACCEPT,
        json={"token": token, "password": "fictional-replacement-password"},
        headers=AUTH_HEADERS,
    )
    assert response.status_code == 409
    account = login(other.client, email)
    assert account["user_id"] == other.user_id
    assert account["organization_id"] == other.organization_id
    invitation = asyncio.run(invitation_state(dashboard.url, email))
    assert invitation["accepted_at"] is None
    events = asyncio.run(invitation_events(dashboard.url, invitation["id"]))
    assert [row["action"] for row in events] == ["invitation.created"]


def test_concurrent_redemption_creates_one_account(dashboard: Dashboard) -> None:
    token = create_invitation(dashboard.owner, "race@example.com")
    ready = Barrier(2)

    def accept(client: TestClient) -> int:
        ready.wait(timeout=5)
        return redeem(client, token).status_code

    clients = (dashboard.browser(), dashboard.browser())
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(accept, client) for client in clients]
        assert sorted(job.result(timeout=10) for job in jobs) == [204, 404]
    assert (
        asyncio.run(
            scalar(
                dashboard.url,
                "SELECT count(*) FROM users WHERE email = 'race@example.com'",
            )
        )
        == 1
    )
    assert (
        asyncio.run(
            scalar(
                dashboard.url,
                "SELECT count(*) FROM audit_events WHERE action = 'invitation.accepted'",
            )
        )
        == 1
    )


def test_page_scripts(dashboard: Dashboard) -> None:
    browser = dashboard.owner.client
    landing = browser.get("/")
    assert landing.status_code == 200
    assert re.findall(r"<script[^>]*>", landing.text) == [
        '<script src="/static/app/theme.js">',
        '<script src="/static/app/language.js" defer>',
    ]
    assert "unsafe-eval" not in landing.headers["content-security-policy"]
    assert 'href="/static/css/dashboard.css"' in landing.text

    nonces = set()
    for path, endpoint in (
        ("/register", "/auth/register"),
        ("/sign-in", "/auth/login"),
        (ACCEPT, ACCEPT),
        (DASHBOARD, "/auth/logout"),
        ("/register", "/auth/register"),
    ):
        response = browser.get(path)
        assert response.status_code == 200
        assert response.text.count('href="/static/css/dashboard.css"') == 1
        assert re.findall(r'<script defer src="([^"]+)"', response.text) == [
            "/static/vendor/htmx.js",
            "/static/vendor/json-enc.js",
            "/static/vendor/alpine.js",
        ]
        policy = response.headers["content-security-policy"]
        scripts = re.findall(r'<script nonce="([^"]+)">', response.text)
        assert len(scripts) == (2 if path in (ACCEPT, DASHBOARD) else 1)
        nonce = scripts[0]
        assert set(scripts) == {nonce}
        assert nonce not in nonces
        nonces.add(nonce)
        assert f"script-src 'self' 'nonce-{nonce}' 'unsafe-eval'" in policy
        assert "'unsafe-inline'" not in policy
        assert "frame-ancestors 'none'" in policy
        assert "form-action 'self'" in policy
        assert f'hx-post="{endpoint}"' in response.text
        assert 'hx-swap="none"' in response.text
        if path != DASHBOARD:
            assert 'hx-ext="json-enc"' in response.text
            assert '"X-ChatHat-Request":"1"' in response.text
        if path == ACCEPT:
            assert 'name="token"' in response.text and ':value="token"' in response.text
            assert ':disabled="!token"' in response.text
            assert "history.replaceState" in response.text


def test_htmx_redirects_only_after_success(dashboard: Dashboard) -> None:
    browser = dashboard.browser()
    headers = {**AUTH_HEADERS, "HX-Request": "true"}
    credentials = {"email": "new@example.com", "password": PASSWORD}
    registration = {**credentials, "organization_name": "New"}
    created = browser.post("/auth/register", json=registration, headers=headers)
    assert created.status_code == 201
    assert created.headers["HX-Redirect"] == DASHBOARD
    assert browser.get(DASHBOARD).status_code == 200

    denied = browser.post("/auth/logout", headers=headers)
    assert denied.status_code == 403
    assert "HX-Redirect" not in denied.headers
    logout = browser.post(
        "/auth/logout",
        headers={**headers, "X-CSRF-Token": created.json()["csrf_token"]},
    )
    assert logout.status_code == 204
    assert logout.headers["HX-Redirect"] == "/sign-in"
    assert browser.get(DASHBOARD).status_code == 401

    failed = browser.post(
        "/auth/login", json={**credentials, "password": "wrong"}, headers=headers
    )
    assert failed.status_code == 401
    assert "HX-Redirect" not in failed.headers
    assert failed.headers["HX-Reswap"] == "none"
    assert failed.json() == {"detail": "Invalid email or password"}
    login_response = browser.post("/auth/login", json=credentials, headers=headers)
    assert login_response.status_code == 200
    assert login_response.headers["HX-Redirect"] == DASHBOARD

    token = create_invitation(dashboard.owner, "invited@example.com")
    guest = dashboard.browser()
    payload = {"token": token, "password": PASSWORD}
    accepted = guest.post(ACCEPT, json=payload, headers=headers)
    assert accepted.status_code == 204
    assert accepted.headers["HX-Redirect"] == "/sign-in"
    replay = guest.post(ACCEPT, json=payload, headers=headers)
    assert replay.status_code == 404
    assert "HX-Redirect" not in replay.headers


def test_landing_page_session_navigation(dashboard: Dashboard) -> None:
    visitor = dashboard.browser()
    public = visitor.get("/")
    assert public.status_code == 200
    assert (
        'rel="icon" type="image/svg+xml" href="/static/app/favicon.svg"' in public.text
    )
    assert public.headers["cache-control"] == "no-store"
    assert 'href="/register"' in public.text
    assert 'href="/sign-in"' in public.text
    assert 'href="/dashboard/view"' not in public.text
    assert "Coming soon" in public.text
    for section in ("features", "how-it-works"):
        assert f'href="#{section}"' in public.text
        assert f'id="{section}"' in public.text

    owner = dashboard.owner
    home = owner.client.get("/")
    assert home.status_code == 200
    assert home.headers["cache-control"] == "no-store"
    assert 'href="/dashboard/view"' in home.text
    assert 'href="/register"' not in home.text
    assert 'href="/sign-in"' not in home.text
    assert "owner@example.com" not in home.text

    visitor.cookies.update(owner.client.cookies)
    logout = owner.client.post(
        "/auth/logout", headers={"X-CSRF-Token": owner.csrf_token}
    )
    assert logout.status_code == 204
    assert visitor.get("/").text == public.text
    assert visitor.get(DASHBOARD).status_code == 401


def test_registration_page_opens_owner_dashboard(dashboard: Dashboard) -> None:
    browser = dashboard.browser()
    assert 'href="/register"' in browser.get("/sign-in").text
    page = browser.get("/register")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert 'href="/sign-in"' in page.text
    assert 'hx-post="/auth/register"' in page.text
    assert 'autocomplete="new-password"' in page.text
    assert 'x-text="error"' in page.text
    for field in ("organization_name", "email", "password"):
        assert f'name="{field}"' in page.text

    register_owner(browser, "maya@example.com", "Northstar")
    home = browser.get(DASHBOARD)
    assert home.status_code == 200
    assert "maya@example.com" in home.text
    assert 'hx-post="/dashboard/invitations"' in home.text


def test_html_dashboard_and_fragment_are_permission_and_tenant_scoped(
    dashboard: Dashboard,
) -> None:
    owner = dashboard.owner
    recipient = dashboard.browser()
    assert recipient.get(DASHBOARD).status_code == 401
    assert recipient.get(MEMBERS).status_code == 401
    for path in ("/sign-in", ACCEPT):
        page = recipient.get(path)
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert page.headers["referrer-policy"] == "no-referrer"
        assert "/static/css/dashboard.css" in page.text
        password_mode = "new-password" if path == ACCEPT else "current-password"
        assert f'autocomplete="{password_mode}"' in page.text

    register_owner(dashboard.browser(), "other@example.com", "South")
    assert (
        redeem(recipient, create_invitation(owner, "member@example.com")).status_code
        == 204
    )
    account = login(recipient, "member@example.com")
    page = recipient.get(DASHBOARD)
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert "member@example.com" in page.text
    assert 'href="/dashboard/account"' in page.text
    settings = recipient.get("/dashboard/account")
    assert settings.status_code == 200
    assert "member@example.com" in settings.text
    assert "owner@example.com" not in settings.text
    assert "Google sign-in is disabled" in settings.text
    assert "/auth/google/link" not in settings.text
    assert "Workspace access" in page.text
    assert 'hx-post="/dashboard/invitations"' not in page.text
    assert 'hx-get="/dashboard/members"' not in page.text
    assert recipient.get(MEMBERS).status_code == 403
    denied = recipient.get("/dashboard/roles", headers={"Accept": "text/html"})
    assert denied.status_code == 403
    assert denied.template.name == "error.html"
    assert "Access denied" in denied.text and 'href="/dashboard/view"' in denied.text
    assert "member@example.com" not in denied.text
    assert "owner@example.com" not in denied.text
    fragment = recipient.get(MEMBERS, headers={"HX-Request": "true"})
    assert fragment.status_code == 403
    assert fragment.headers["HX-Reswap"] == "none"
    assert fragment.json() == {"detail": "Permission required"}

    role = owner.client.post(
        "/organizations/roles",
        headers={"X-CSRF-Token": owner.csrf_token},
        json={"name": "Directory Reader", "permissions": ["members.read"]},
    )
    assert role.status_code == 201
    assert (
        owner.client.put(
            f"/organizations/members/{account['user_id']}/role",
            headers={"X-CSRF-Token": owner.csrf_token},
            json={"role_id": role.json()["id"]},
        ).status_code
        == 204
    )
    directory_page = recipient.get(DASHBOARD)
    assert 'hx-get="/dashboard/members"' in directory_page.text
    assert "Workspace access" not in directory_page.text

    fragment = recipient.get(MEMBERS, headers={"HX-Request": "true"})
    assert fragment.status_code == 200
    assert fragment.headers["content-type"].startswith("text/html")
    assert fragment.headers["cache-control"] == "no-store"
    assert "<html" not in fragment.text
    assert "member@example.com" in fragment.text
    assert "owner@example.com" in fragment.text
    assert "other@example.com" not in fragment.text


def test_invitation_mutation_requires_owner_session_and_matching_csrf(
    dashboard: Dashboard,
) -> None:
    owner = dashboard.owner
    recipient = dashboard.browser()
    other = register_owner(dashboard.browser(), "other@example.com", "South")
    data = {"email": "new@example.com"}
    assert recipient.post(INVITATIONS, data=data).status_code == 401
    assert owner.client.post(INVITATIONS, data=data).status_code == 403
    assert (
        owner.client.post(
            INVITATIONS,
            data=data,
            headers={"HX-Request": "true", "X-CSRF-Token": other.csrf_token},
        ).status_code
        == 403
    )
    assert asyncio.run(scalar(dashboard.url, "SELECT count(*) FROM invitations")) == 0

    token = create_invitation(owner, "member@example.com")
    body = {"token": token, "password": PASSWORD}
    assert recipient.post(ACCEPT, json=body).status_code == 403
    assert recipient.post(ACCEPT, data=body, headers=AUTH_HEADERS).status_code == 415
    assert redeem(recipient, token).status_code == 204
    account = login(recipient, "member@example.com")
    assert (
        recipient.post(
            INVITATIONS,
            data=data,
            headers={"HX-Request": "true", "X-CSRF-Token": str(account["csrf_token"])},
        ).status_code
        == 403
    )

    page = owner.client.get("/dashboard", headers={"Accept": "text/html"})
    assert page.status_code == 200 and page.url.path == DASHBOARD
    hx_headers = re.findall(r"hx-headers='([^']+)'", page.text)
    assert len(hx_headers) == 2
    logout_headers, headers = [json.loads(unescape(value)) for value in hx_headers]
    assert logout_headers == headers == {"X-CSRF-Token": owner.csrf_token}
    assert owner.client.post(INVITATIONS, data=data, headers=headers).status_code == 201
    assert asyncio.run(scalar(dashboard.url, "SELECT count(*) FROM invitations")) == 2


def test_theme_and_workspace_layout(dashboard: Dashboard) -> None:
    browser = dashboard.owner.client
    workspace = (
        DASHBOARD,
        "/dashboard/account",
        "/dashboard/roles",
        "/dashboard/organization",
    )
    for path in ("/", "/register", "/sign-in", ACCEPT, *workspace):
        page = browser.get(path)
        assert page.status_code == 200
        html = page.text
        assert 'data-theme="dark"' in html
        assert html.count("data-theme-toggle") == 1
        assert html.count("/static/app/theme.js") == 1
        assert html.index("/static/app/theme.js") < html.index(
            "/static/css/dashboard.css"
        )
        assert "Switch to light theme" in html and "Switch to dark theme" in html
        if path in workspace:
            assert html.index("<header") < html.index("<main") < html.index("<footer")
            assert 'aria-label="Workspace"' in html
            assert 'href="/dashboard/account"' in html
            assert 'href="/dashboard/view"' in html
    fragment = browser.get("/dashboard/members")
    assert fragment.status_code == 200
    assert "data-theme-toggle" not in fragment.text
    assert "<script" not in fragment.text


def test_shared_language_across_pages_and_fragments(dashboard: Dashboard) -> None:
    browser = dashboard.owner.client
    browser.cookies.set("chathat_language", "ar")
    for path, text in {
        "/": "حوّل موقعك",
        "/register": "أنشئ حسابك",
        "/sign-in": "مرحبًا بعودتك",
        ACCEPT: "انضم إلى فريقك",
        DASHBOARD: "لوحة تحكم الفريق",
        "/dashboard/account": "إعدادات الحساب",
        "/dashboard/organization": "ملف المؤسسة",
        "/dashboard/roles": "قارئ دليل الأعضاء",
        "/staff/login": "دخول الموظفين",
    }.items():
        page = browser.get(path, headers={"Accept-Language": "en-US"})
        assert page.status_code == 200
        assert 'lang="ar"' in page.text and 'dir="rtl"' in page.text
        assert page.text.count("data-language-toggle") == 1
        assert text in page.text, path
        assert "English" in page.text
        assert page.headers["cache-control"] == "no-store"

    members = browser.get(MEMBERS, headers={"HX-Request": "true"})
    assert "أعضاء المؤسسة" in members.text and "مالك" in members.text
    invalid = browser.post(
        INVITATIONS,
        headers={"HX-Request": "true", "X-CSRF-Token": dashboard.owner.csrf_token},
        data={"email": "private-value"},
    )
    assert invalid.status_code == 422
    assert invalid.headers["hx-reswap"] == "none"
    assert invalid.json() == {"detail": "تحقق من البيانات المدخلة."}
    assert "owner@example.com" in members.text
    invite = browser.post(
        INVITATIONS,
        headers={"HX-Request": "true", "X-CSRF-Token": dashboard.owner.csrf_token},
        data={"email": "invitee@example.com"},
    )
    assert invite.status_code == 201
    assert "الدعوة جاهزة" in invite.text and "نسخ الرابط" in invite.text
    for fragment in (members, invite):
        assert "<html" not in fragment.text and "<script" not in fragment.text
        assert "data-language-toggle" not in fragment.text
    assert "Welcome back" in dashboard.browser().get("/sign-in").text
    browser.cookies.set("chathat_language", "en")
    assert "Team dashboard" in browser.get(DASHBOARD).text
    assert "Organization members" in browser.get(MEMBERS).text
