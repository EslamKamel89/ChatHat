import asyncio
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass

import asyncpg
import pytest
from fastapi.testclient import TestClient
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

ME = "/organizations/me"
MEMBERS = "/organizations/members"
ROLES = "/organizations/roles"
PASSWORD = "fictional-test-password"
AUTH_HEADERS = {"X-ChatHat-Request": "1"}


@dataclass
class Actor:
    client: TestClient
    organization_id: int
    user_id: int
    csrf: dict[str, str]


@dataclass
class Scenario:
    url: URL
    owner: Actor
    other: Actor
    member: Actor
    anonymous: TestClient
    directory_role_id: int
    profile_role_id: int


@pytest.fixture
def scenario() -> Iterator[Scenario]:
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

        def sign_in(email: str, organization: str | None = None) -> Actor:
            client = browser()
            payload = {"email": email, "password": PASSWORD}
            if organization is None:
                path, expected = "/auth/login", 200
            else:
                path, expected = "/auth/register", 201
                payload["organization_name"] = organization
            response = client.post(path, json=payload, headers=AUTH_HEADERS)
            assert response.status_code == expected, response.text
            data = response.json()
            return Actor(
                client,
                data["organization_id"],
                data["user_id"],
                {"X-CSRF-Token": data["csrf_token"]},
            )

        owner = sign_in("owner@example.com", "North")
        other = sign_in("other@example.com", "South")
        asyncio.run(
            execute(
                url,
                "INSERT INTO users (organization_id, email, password_hash, is_owner) "
                "SELECT organization_id, 'member@example.com', password_hash, false "
                "FROM users WHERE email = 'owner@example.com'",
            )
        )
        catalog = owner.client.get(ROLES)
        assert catalog.status_code == 200
        shared = {
            role["name"]: role["id"] for role in catalog.json() if role["scope_id"] == 0
        }
        yield Scenario(
            url,
            owner,
            other,
            sign_in("member@example.com"),
            browser(),
            directory_role_id=shared["Member directory reader"],
            profile_role_id=shared["Organization profile reader"],
        )


def create_role(owner: Actor, permissions: list[str]) -> int:
    response = owner.client.post(
        ROLES, json={"name": "Reader", "permissions": permissions}, headers=owner.csrf
    )
    assert response.status_code == 201, response.text
    assert response.json()["scope_id"] == owner.organization_id
    return response.json()["id"]


def assignment_path(target: Actor) -> str:
    return f"{MEMBERS}/{target.user_id}/role"


def test_permission_matrix_and_live_revocation(scenario: Scenario) -> None:
    owner, member = scenario.owner, scenario.member
    assignment = assignment_path(member)
    assert scenario.anonymous.get(ME).status_code == 401
    assert owner.client.get(ME).json() == {"id": owner.organization_id, "name": "North"}
    assert owner.client.get(MEMBERS).status_code == 200
    assert member.client.get(ME).status_code == 403
    assert member.client.get(MEMBERS).status_code == 403

    custom_id = create_role(owner, ["organization.read"])
    catalog = owner.client.get(ROLES)
    assert catalog.status_code == 200
    assert {row["id"]: row["scope_id"] for row in catalog.json()} == {
        scenario.directory_role_id: 0,
        scenario.profile_role_id: 0,
        custom_id: owner.organization_id,
    }
    assert (
        owner.client.post(
            ROLES, json={"name": "Reader", "permissions": []}, headers=owner.csrf
        ).status_code
        == 409
    )
    assert (
        owner.client.put(
            assignment, json={"role_id": custom_id}, headers=owner.csrf
        ).status_code
        == 204
    )
    assert member.client.get(ME).status_code == 200
    assert member.client.get(MEMBERS).status_code == 403
    assert (
        owner.client.put(
            f"{ROLES}/{custom_id}/permissions",
            json={"permissions": []},
            headers=owner.csrf,
        ).status_code
        == 200
    )
    assert member.client.get(ME).status_code == 403

    for _ in range(2):
        assert (
            owner.client.put(
                assignment,
                json={"role_id": scenario.directory_role_id},
                headers=owner.csrf,
            ).status_code
            == 204
        )
    assert (
        asyncio.run(
            scalar(
                scenario.url,
                f"SELECT role_scope_id FROM users WHERE id = {member.user_id}",
            )
        )
        == 0
    )
    directory = member.client.get(MEMBERS)
    assert directory.status_code == 200
    assert {row["id"] for row in directory.json()} == {owner.user_id, member.user_id}

    assert (
        owner.client.put(
            assignment, json={"role_id": None}, headers=owner.csrf
        ).status_code
        == 204
    )
    assert member.client.get(MEMBERS).status_code == 403
    assert (
        asyncio.run(
            scalar(
                scenario.url,
                "SELECT role_scope_id IS NULL AND role_id IS NULL "
                f"FROM users WHERE id = {member.user_id}",
            )
        )
        is True
    )
    assert asyncio.run(
        scalar(scenario.url, "SELECT array_agg(action ORDER BY id) FROM audit_events")
    ) == [
        "role.created",
        "member.role_changed",
        "role.permissions_changed",
        "member.role_changed",
        "member.role_changed",
    ]


def test_shared_role_is_protected_and_members_cannot_escalate(
    scenario: Scenario,
) -> None:
    owner, member = scenario.owner, scenario.member
    payload = {"name": "Escalated", "permissions": ["organization.read"]}
    assert owner.client.post(ROLES, json=payload).status_code == 403
    assert (
        member.client.post(ROLES, json=payload, headers=member.csrf).status_code == 403
    )
    assert (
        member.client.put(
            assignment_path(member),
            json={"role_id": scenario.directory_role_id},
            headers=member.csrf,
        ).status_code
        == 403
    )
    assert (
        owner.client.put(
            assignment_path(owner),
            json={"role_id": scenario.directory_role_id},
            headers=owner.csrf,
        ).status_code
        == 409
    )
    assert (
        owner.client.put(
            f"{ROLES}/{scenario.directory_role_id}/permissions",
            json={"permissions": []},
            headers=owner.csrf,
        ).status_code
        == 404
    )
    invalid = owner.client.post(
        ROLES, json={"name": "Escalated", "permissions": ["owner"]}, headers=owner.csrf
    )
    assert invalid.status_code == 422
    assert isinstance(invalid.json()["detail"], list)
    assert asyncio.run(scalar(scenario.url, "SELECT count(*) FROM audit_events")) == 0


def test_foreign_and_forged_scope_are_rejected(scenario: Scenario) -> None:
    owner, other, member = scenario.owner, scenario.other, scenario.member
    foreign_role = create_role(other, ["members.read"])
    assignment = assignment_path(member)
    assert other.client.get(ME).json() == {"id": other.organization_id, "name": "South"}
    assert {row["id"] for row in owner.client.get(ROLES).json()} == {
        scenario.directory_role_id,
        scenario.profile_role_id,
    }
    assert (
        owner.client.put(
            assignment_path(other), json={"role_id": None}, headers=owner.csrf
        ).status_code
        == 404
    )
    assert (
        owner.client.put(
            assignment, json={"role_id": foreign_role}, headers=owner.csrf
        ).status_code
        == 404
    )
    assert (
        owner.client.put(
            f"{ROLES}/{foreign_role}/permissions",
            json={"permissions": []},
            headers=owner.csrf,
        ).status_code
        == 404
    )

    for forged in (
        {"role_id": foreign_role, "role_scope_id": 0},
        {"role_id": None, "organization_id": other.organization_id},
    ):
        assert (
            owner.client.put(assignment, json=forged, headers=owner.csrf).status_code
            == 422
        )

    with pytest.raises(asyncpg.ForeignKeyViolationError) as bad_pair:
        asyncio.run(
            execute(
                scenario.url,
                f"UPDATE users SET role_scope_id = 0, role_id = {foreign_role} "
                f"WHERE id = {member.user_id}",
            )
        )
    assert bad_pair.value.constraint_name == "fk_users_role_scope_role_id"

    with pytest.raises(asyncpg.CheckViolationError) as foreign_scope:
        asyncio.run(
            execute(
                scenario.url,
                f"UPDATE users SET role_scope_id = {other.organization_id}, "
                f"role_id = {foreign_role} WHERE id = {member.user_id}",
            )
        )
    assert foreign_scope.value.constraint_name == "ck_users_valid_role_scope"
    assert asyncio.run(scalar(scenario.url, "SELECT count(*) FROM audit_events")) == 1


def test_owner_role_management_page(scenario: Scenario) -> None:
    owner, member = scenario.owner, scenario.member
    page = "/dashboard/roles"
    assert scenario.anonymous.get(page).status_code == 401
    assert member.client.get(page).status_code == 403
    assert page not in member.client.get("/dashboard/view").text
    assert page in owner.client.get("/dashboard/view").text
    foreign = create_role(scenario.other, [])
    role = create_role(owner, ["members.read"])
    response = owner.client.get(page)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    html = response.text
    assert "member@example.com" in html
    assert "other@example.com" not in html
    assert assignment_path(owner) not in html
    assert f'hx-put="{assignment_path(member)}"' in html
    assert f'hx-post="{ROLES}"' in html
    assert f'hx-put="{ROLES}/{role}/permissions"' in html
    assert f"{ROLES}/{scenario.directory_role_id}/permissions" not in html
    assert f'value="{scenario.directory_role_id}"' in html
    assert f'value="{foreign}"' not in html
    assert "Member directory reader" in html
    assert "Organization profile reader" in html
    assert "Shared · read only" in html
    assert "View organization profile" in html
    assert "View members" in html
    assert owner.csrf["X-CSRF-Token"] in html
    for selected, directory, profile in (
        (role, 200, 403),
        (scenario.directory_role_id, 200, 403),
        (scenario.profile_role_id, 403, 200),
        (None, 403, 403),
    ):
        saved = owner.client.put(
            assignment_path(member), json={"role_id": selected}, headers=owner.csrf
        )
        assert saved.status_code == 204
        refreshed = owner.client.get(page).text
        options = " ".join(refreshed.split())
        if selected is not None:
            assert f'value="{selected}" selected' in options
        else:
            assert " selected" not in options
        assert member.client.get("/dashboard/members").status_code == directory
        assert member.client.get("/dashboard/organization").status_code == profile


def test_organization_profile_uses_only_the_signed_in_tenant(
    scenario: Scenario,
) -> None:
    path = "/dashboard/organization"
    assert scenario.anonymous.get(path).status_code == 401
    for actor, name, foreign in (
        (scenario.owner, "North", scenario.other),
        (scenario.other, "South", scenario.owner),
    ):
        assert f'href="{path}"' in actor.client.get("/dashboard/view").text
        params = {"organization_id": foreign.organization_id}
        profile = actor.client.get(path, params=params)
        assert profile.status_code == 200
        assert profile.headers["cache-control"] == "no-store"
        assert profile.text.count("<script") == 2
        assert '<script src="/static/app/language.js" defer></script>' in profile.text
        assert '<script src="/static/app/theme.js"></script>' in profile.text
        assert "unsafe-eval" not in profile.headers["content-security-policy"]
        assert name in profile.text
        assert foreign.client.get(ME).json()["name"] not in profile.text
        assert actor.client.get(ME, params=params).json() == {
            "id": actor.organization_id,
            "name": name,
        }
        assert f'<span class="font-mono">{actor.organization_id}</span>' in profile.text
        assert "Owner" in profile.text
        assert 'href="/dashboard/roles"' in profile.text
        assert "No access" not in profile.text


def test_profile_access_changes_without_signing_in_again(scenario: Scenario) -> None:
    owner, member = scenario.owner, scenario.member
    path = "/dashboard/organization"
    dashboard = "/dashboard/view"
    assert path not in member.client.get(dashboard).text
    assert member.client.get(path).status_code == 403
    role = create_role(owner, ["organization.read"])
    result = owner.client.put(
        assignment_path(member), json={"role_id": role}, headers=owner.csrf
    )
    assert result.status_code == 204
    home = member.client.get(dashboard)
    assert path in home.text
    assert "/dashboard/members" not in home.text
    profile = member.client.get(path)
    assert profile.status_code == 200
    assert "North" in profile.text
    assert "member@example.com" in profile.text
    assert "owner@example.com" not in profile.text
    assert "Reader" in profile.text
    assert "No access" in profile.text
    assert "/dashboard/roles" not in profile.text
    member.client.cookies.set("chathat_language", "ar")
    translated = member.client.get(path).text
    assert "لا توجد صلاحية" in translated
    assert "Reader" in translated and "North" in translated
    assert "owner@example.com" not in translated
    member.client.cookies.set("chathat_language", "en")

    permissions = f"{ROLES}/{role}/permissions"
    granted = owner.client.put(
        permissions,
        json={"permissions": ["organization.read", "members.read"]},
        headers=owner.csrf,
    )
    assert granted.status_code == 200
    assert "No access" not in member.client.get(path).text

    revoked = owner.client.put(
        permissions, json={"permissions": ["members.read"]}, headers=owner.csrf
    )
    assert revoked.status_code == 200
    home = member.client.get(dashboard)
    assert path not in home.text
    assert "/dashboard/members" in home.text
    for endpoint in (path, ME):
        denied = member.client.get(endpoint)
        assert denied.status_code == 403
        assert "North" not in denied.text


def test_shared_profile_role_is_read_only_and_scoped_to_each_workspace(
    scenario: Scenario,
) -> None:
    owner, member, other = scenario.owner, scenario.member, scenario.other
    asyncio.run(
        execute(
            scenario.url,
            """INSERT INTO roles (name, permissions)
        VALUES ('Profile <reader>', '["organization.read"]')""",
        )
    )
    roles = owner.client.get(ROLES).json()
    shared = next(role for role in roles if role["name"] == "Profile <reader>")
    role_id = shared["id"]
    saved = owner.client.put(
        assignment_path(member), json={"role_id": role_id}, headers=owner.csrf
    )
    assert saved.status_code == 204
    for actor in (owner, other):
        page = actor.client.get("/dashboard/roles")
        assert page.status_code == 200
        assert "Profile &lt;reader&gt;" in page.text
        assert f"{ROLES}/{role_id}/permissions" not in page.text
    empty = other.client.get("/dashboard/roles").text
    assert "Invite a member" in empty
    assert "member@example.com" not in empty
    profile = member.client.get(
        "/dashboard/organization", params={"organization_id": other.organization_id}
    )
    assert profile.status_code == 200
    assert "Profile &lt;reader&gt;" in profile.text
    assert "Profile <reader>" not in profile.text
    assert "North" in profile.text
    assert "South" not in profile.text
    assert member.client.get("/dashboard/members").status_code == 403
