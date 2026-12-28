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
from chathat.core.tests.database.support import disposable_database, execute, migrate, scalar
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
    shared_id: int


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
        shared_id = asyncio.run(
            scalar(
                url,
                """INSERT INTO roles (name, permissions)
                   VALUES ('Reader', '["members.read"]') RETURNING id""",
            )
        )
        assert isinstance(shared_id, int)
        yield Scenario(
            url, owner, other, sign_in("member@example.com"), browser(), shared_id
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
        scenario.shared_id: 0,
        custom_id: owner.organization_id,
    }
    assert owner.client.post(
        ROLES, json={"name": "Reader", "permissions": []}, headers=owner.csrf
    ).status_code == 409
    assert owner.client.put(
        assignment, json={"role_id": custom_id}, headers=owner.csrf
    ).status_code == 204
    assert member.client.get(ME).status_code == 200
    assert member.client.get(MEMBERS).status_code == 403
    assert owner.client.put(
        f"{ROLES}/{custom_id}/permissions", json={"permissions": []}, headers=owner.csrf
    ).status_code == 200
    assert member.client.get(ME).status_code == 403

    for _ in range(2):
        assert owner.client.put(
            assignment, json={"role_id": scenario.shared_id}, headers=owner.csrf
        ).status_code == 204
    assert asyncio.run(
        scalar(scenario.url, f"SELECT role_scope_id FROM users WHERE id = {member.user_id}")
    ) == 0
    directory = member.client.get(MEMBERS)
    assert directory.status_code == 200
    assert {row["id"] for row in directory.json()} == {owner.user_id, member.user_id}

    assert owner.client.put(
        assignment, json={"role_id": None}, headers=owner.csrf
    ).status_code == 204
    assert member.client.get(MEMBERS).status_code == 403
    assert asyncio.run(
        scalar(
            scenario.url,
            "SELECT role_scope_id IS NULL AND role_id IS NULL "
            f"FROM users WHERE id = {member.user_id}",
        )
    ) is True
    assert asyncio.run(
        scalar(scenario.url, "SELECT array_agg(action ORDER BY id) FROM audit_events")
    ) == [
        "role.created",
        "member.role_changed",
        "role.permissions_changed",
        "member.role_changed",
        "member.role_changed",
    ]


def test_shared_role_is_protected_and_members_cannot_escalate(scenario: Scenario) -> None:
    owner, member = scenario.owner, scenario.member
    payload = {"name": "Escalated", "permissions": ["organization.read"]}
    assert owner.client.post(ROLES, json=payload).status_code == 403
    assert member.client.post(ROLES, json=payload, headers=member.csrf).status_code == 403
    assert member.client.put(
        assignment_path(member), json={"role_id": scenario.shared_id}, headers=member.csrf
    ).status_code == 403
    assert owner.client.put(
        assignment_path(owner), json={"role_id": scenario.shared_id}, headers=owner.csrf
    ).status_code == 409
    assert owner.client.put(
        f"{ROLES}/{scenario.shared_id}/permissions",
        json={"permissions": []},
        headers=owner.csrf,
    ).status_code == 404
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
    assert {row["id"] for row in owner.client.get(ROLES).json()} == {scenario.shared_id}
    assert owner.client.put(
        assignment_path(other), json={"role_id": None}, headers=owner.csrf
    ).status_code == 404
    assert owner.client.put(
        assignment, json={"role_id": foreign_role}, headers=owner.csrf
    ).status_code == 404
    assert owner.client.put(
        f"{ROLES}/{foreign_role}/permissions",
        json={"permissions": []},
        headers=owner.csrf,
    ).status_code == 404

    for forged in (
        {"role_id": foreign_role, "role_scope_id": 0},
        {"role_id": None, "organization_id": other.organization_id},
    ):
        assert owner.client.put(assignment, json=forged, headers=owner.csrf).status_code == 422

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
