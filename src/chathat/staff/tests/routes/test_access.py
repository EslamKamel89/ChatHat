import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from secrets import token_urlsafe
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.engine import URL
from sqlmodel import select

from chathat.auth.services.authentication import csrf_token, session_digest
from chathat.core.settings.config import Config
from chathat.core.tests.database.support import (
    database_resources,
    disposable_database,
    execute,
    migrate,
    scalar,
)
from chathat.main import create_app
from chathat.staff.commands.bootstrap import manage
from chathat.staff.commands.demo import run
from chathat.staff.models.access import (
    StaffEvent,
    StaffSession,
    PlatformOperator,
    PlatformPermission,
    PlatformOperatorPermission,
)
from chathat.staff.database.permissions import operator_permissions

ORIGIN = "https://staff.example"
COOKIE = "__Host-chathat_staff"


def staff_config(url: URL) -> Config:
    return Config(
        environment="test",
        public_origin=ORIGIN,
        google_client_id="",
        google_client_secret=SecretStr(""),
        google_redirect_uri="",
        google_oauth_cookie_key=SecretStr(""),
        database_url=SecretStr(url.render_as_string(hide_password=False)),
    )


async def command(
    url: URL,
    action: str,
    password: str = "",
    *,
    username: str = "tester",
    permissions: tuple[str, ...] = (),
) -> bool:
    async with database_resources(url) as db, db.sessions() as session:
        return await manage(
            session, action, username, password, permissions=permissions
        )


async def check_history(url: URL) -> None:
    async with database_resources(url) as db, db.sessions() as session:
        assert not (await session.exec(select(StaffSession))).all()
        operator = (await session.exec(select(PlatformOperator))).one()
        assert operator.disabled and operator.id is not None
        assert not await operator_permissions(session, operator.id)
        events = (await session.exec(select(StaffEvent).order_by(StaffEvent.id))).all()
        assert [(event.actor, event.action, event.target_id) for event in events] == [
            ("bootstrap", "create", operator.id),
            ("bootstrap", "grant", operator.id),
            (f"operator:{operator.id}", "login", operator.id),
            (f"operator:{operator.id}", "logout", operator.id),
            (f"operator:{operator.id}", "login", operator.id),
            (f"operator:{operator.id}", "login", operator.id),
            ("bootstrap", "revoke", operator.id),
            ("bootstrap", "disable", operator.id),
        ]


def test_staff_login_form_validation() -> None:
    username = "operator" * 8
    password = token_urlsafe(192)
    credentials = {"username": username, "password": password}
    headers = {"Origin": ORIGIN}
    with disposable_database() as url:
        migrate(url, "head")
        assert asyncio.run(command(url, "create", password, username=username))
        assert asyncio.run(
            command(url, "grant", permissions=("staff.access",), username=username)
        )
        with TestClient(
            create_app(config=staff_config(url)),
            base_url=ORIGIN,
            follow_redirects=False,
        ) as client:
            assert client.post("/staff/login", data={}).status_code == 403
            assert (
                client.post(
                    "/staff/login", json=credentials, headers=headers
                ).status_code
                == 401
            )
            for invalid in (
                {"username": username},
                {"password": password},
                {**credentials, "username": ""},
                {**credentials, "username": username + "x"},
                {**credentials, "username": "invalid\x00operator"},
                {**credentials, "password": ""},
                {**credentials, "password": password + "x"},
            ):
                denied = client.post("/staff/login", data=invalid, headers=headers)
                assert denied.status_code == 401
                assert denied.headers["content-type"].startswith("text/html")
                assert denied.headers["cache-control"] == "no-store"
                assert "Sign-in failed" in denied.text and 'role="alert"' in denied.text
                assert 'data-reload-url="/staff/login"' in denied.text
                assert username not in denied.text and password not in denied.text
                assert COOKIE not in client.cookies
            client.cookies.set("chathat_language", "ar")
            denied = client.post(
                "/staff/login", data={"username": username}, headers=headers
            )
            assert "تعذر تسجيل الدخول" in denied.text and username not in denied.text
            for fields in (
                {"username": username},
                {"username": username, "password": "wrong"},
            ):
                inline = client.post(
                    "/staff/login",
                    data=fields,
                    headers={**headers, "HX-Request": "true"},
                )
                assert inline.status_code == 401 and "hx-redirect" not in inline.headers
                assert inline.headers["hx-reswap"] == "none"
                assert "تعذر تسجيل الدخول" in inline.json()["detail"]
                assert username not in inline.text
            assert asyncio.run(scalar(url, "SELECT count(*) FROM staff_sessions")) == 0
            assert (
                client.post(
                    "/staff/login", data=credentials, headers=headers
                ).status_code
                == 303
            )


def test_concurrent_staff_logout_records_one_revocation() -> None:
    with disposable_database() as url:
        migrate(url, "head")
        password = token_urlsafe()
        assert asyncio.run(command(url, "create", password))
        assert asyncio.run(command(url, "grant", permissions=("staff.access",)))
        with TestClient(
            create_app(config=staff_config(url)),
            base_url=ORIGIN,
            follow_redirects=False,
        ) as client:
            login = client.post(
                "/staff/login",
                data={"username": "tester", "password": password},
                headers={"Origin": ORIGIN},
            )
            assert login.status_code == 303
            token = client.cookies[COOKIE]
            start = Barrier(2, timeout=5)

            def logout() -> int:
                start.wait()
                return client.post(
                    "/staff/logout",
                    headers={"Cookie": f"{COOKIE}={token}"},
                    data={"csrf": csrf_token(token)},
                ).status_code

            with ThreadPoolExecutor(max_workers=2) as workers:
                first, second = workers.submit(logout), workers.submit(logout)
                assert sorted([first.result(), second.result()]) == [303, 403]
        assert asyncio.run(scalar(url, "SELECT count(*) FROM staff_sessions")) == 0
        assert (
            asyncio.run(
                scalar(url, "SELECT count(*) FROM staff_events WHERE action = 'logout'")
            )
            == 1
        )


def test_staff_access() -> None:
    with disposable_database() as url:
        migrate(url, "head")
        config = staff_config(url)
        password = token_urlsafe()
        credentials = {"username": "tester", "password": password}
        headers = {"Origin": ORIGIN}
        assert asyncio.run(command(url, "create", password))
        assert not asyncio.run(command(url, "create", token_urlsafe()))
        # The proxy can forward a different host from the browser's public origin.
        upstream = "https://api.internal:8443"
        with TestClient(
            create_app(config=config), base_url=upstream, follow_redirects=False
        ) as client:
            default = client.get("/staff/login", headers={"Accept-Language": "ar-EG"})
            assert 'dir="ltr"' in default.text and "Staff sign-in" in default.text
            assert 'action="/staff/login"' in default.text
            assert "<nav" not in default.text and 'name="csrf"' not in default.text
            client.cookies.set("chathat_language", "ar")
            arabic = client.get("/staff/login", headers={"Accept-Language": "en"})
            assert 'dir="rtl"' in arabic.text and "دخول الموظفين" in arabic.text
            assert client.get("/staff").status_code == 403
            guest = client.get("/staff", headers={"Accept": "text/html"})
            assert (
                guest.status_code == 303 and guest.headers["location"] == "/staff/login"
            )
            assert guest.headers["cache-control"] == "no-store"
            # A TLS-terminating proxy can also use HTTP on its internal hop.
            denied = client.post(
                "http://api.internal:8000/staff/login",
                data=credentials,
                headers=headers,
            )
            assert denied.status_code == 401
            assert "تعذر تسجيل الدخول" in denied.text and password not in denied.text
            assert 'action="/staff/login"' in denied.text
            assert "/staff/logout" not in denied.text and "<nav" not in denied.text
            assert asyncio.run(command(url, "grant", permissions=("staff.access",)))
            assert not asyncio.run(command(url, "grant", permissions=("staff.access",)))
            for invalid in (
                {},
                {"Origin": "null"},
                {"Origin": upstream},
                {"Origin": "http://staff.example"},
                {"Origin": "https://staff.example:8443"},
                {"Origin": "https://elsewhere.example", "Host": "elsewhere.example"},
                {
                    "Origin": "https://staff.example.other",
                    "X-Forwarded-Host": "staff.example.other",
                },
                [("Origin", ORIGIN), ("Origin", "https://elsewhere.example")],
            ):
                rejected = client.post(
                    "/staff/login", data=credentials, headers=invalid
                )
                assert rejected.status_code == 403
                assert "رُفض الطلب" in rejected.text and password not in rejected.text
                assert rejected.template.name == "error.html"
                assert 'data-reload-url="/staff/login"' in rejected.text
                assert "دخول الموظفين" in rejected.text
                assert "set-cookie" not in rejected.headers
            assert (
                client.post(
                    "/staff/login",
                    data={**credentials, "password": "bad"},
                    headers=headers,
                ).status_code
                == 401
            )
            login = client.post("/staff/login", data=credentials, headers=headers)
            assert login.status_code == 303
            assert all(
                flag in login.headers["set-cookie"].lower()
                for flag in ("secure", "httponly", "samesite=strict")
            )
            token = client.cookies[COOKIE]
            assert client.get("/dashboard").status_code == 401
            home = client.get("/staff")
            assert home.status_code == 200
            assert "صفحة الموظفين" in home.text and "تسجيل الخروج" in home.text
            assert 'aria-label="مساحة عمل الموظفين"' in home.text
            assert 'action="/staff/logout"' in home.text
            assert (
                'name="password"' not in home.text
                and 'href="/dashboard' not in home.text
            )
            assert csrf_token(token) in home.text and token not in home.text
            for response in (default, denied, home):
                assert response.headers["cache-control"] == "no-store"
                assert (
                    "frame-ancestors 'none'"
                    in response.headers["content-security-policy"]
                )
            for data in ({}, {"csrf": ""}, {"csrf": "bad"}, {"csrf": "رمز-خاطئ"}):
                rejected = client.post("/staff/logout", data=data)
                assert rejected.status_code == 403
                assert "رُفض الطلب" in rejected.text
                assert rejected.template.name == "error.html"
                assert 'data-reload-url="/staff"' in rejected.text
                assert 'href="/staff"' in rejected.text
                assert "صفحة الموظفين" in rejected.text
                assert rejected.headers["content-type"].startswith("text/html")
                assert rejected.headers["cache-control"] == "no-store"
                assert csrf_token(token) not in rejected.text
                assert token not in rejected.text and "رمز-خاطئ" not in rejected.text
                assert "/staff/logout" not in rejected.text
                assert client.cookies[COOKIE] == token
                assert client.get("/staff").status_code == 200
            assert (
                client.post(
                    "/staff/logout", json={"csrf": csrf_token(token)}
                ).status_code
                == 403
            )
            assert (
                client.post(
                    "/staff/logout", data={"csrf": csrf_token(token)}
                ).status_code
                == 303
            )
            assert COOKIE not in client.cookies
            assert (
                client.get(
                    "/staff", headers={"Cookie": f"{COOKIE}={token}"}
                ).status_code
                == 403
            )
            customer = client.post(
                "/auth/register",
                json={
                    "organization_name": "Test",
                    "email": "owner@example.com",
                    "password": password,
                },
                headers={"X-ChatHat-Request": "1"},
            )
            assert customer.status_code == 201
            assert client.get("/staff").status_code == 403
            dashboard = client.cookies["__Host-chathat_session"]
            assert (
                client.get(
                    "/staff", headers={"Cookie": f"{COOKIE}={dashboard}"}
                ).status_code
                == 403
            )
            assert (
                client.post(
                    "/staff/login", data=credentials, headers=headers
                ).status_code
                == 303
            )
            assert client.get("/staff").status_code == 200
            previous = client.cookies[COOKIE]
            replacement = client.post("/staff/login", data=credentials, headers=headers)
            assert replacement.status_code == 303
            assert client.cookies[COOKIE] != previous
            replay = client.get("/staff", headers={"Cookie": f"{COOKIE}={previous}"})
            assert replay.status_code == 403
            assert client.get("/staff").status_code == 200
            assert asyncio.run(command(url, "disable"))
            assert not asyncio.run(command(url, "disable"))
            with pytest.raises(ValueError):
                asyncio.run(command(url, "grant", permissions=("staff.access",)))
            assert client.get("/staff").status_code == 403
            assert client.post("/staff/logout").status_code == 403
            assert (
                client.post(
                    "/staff/login", data=credentials, headers=headers
                ).status_code
                == 401
            )
            assert client.get("/dashboard").status_code == 200
        asyncio.run(check_history(url))
        migrate(url, "0007_invitation_owner", downgrade=True)
        migrate(url, "head")


def test_demo_refuses_test_databases() -> None:
    for environment in ("test", "development"):
        with pytest.raises(SystemExit):
            asyncio.run(
                run(
                    Config(
                        environment=environment,
                        google_client_id="",
                        google_client_secret=SecretStr(""),
                        google_redirect_uri="",
                        google_oauth_cookie_key=SecretStr(""),
                        database_url=SecretStr(
                            "postgresql+asyncpg://test-db/chathat_test"
                        ),
                    )
                )
            )


@pytest.mark.parametrize("failure", ["expired", "permission", "disabled"])
def test_server_rechecks_access(failure: str) -> None:
    token = token_urlsafe(32)

    async def prepare(url: URL) -> None:
        async with database_resources(url) as db, db.sessions.begin() as session:
            operator = PlatformOperator(
                username="blocked",
                password_hash="unused",
                disabled=failure == "disabled",
            )
            session.add(operator)
            await session.flush()
            assert operator.id is not None
            if failure != "permission":
                access = (
                    await session.exec(
                        select(PlatformPermission).where(
                            PlatformPermission.code == "staff.access"
                        )
                    )
                ).one()
                session.add(
                    PlatformOperatorPermission(
                        operator_id=operator.id, permission_id=access.id
                    )
                )
            session.add(
                StaffSession(
                    operator_id=operator.id,
                    token_digest=session_digest(token),
                    expires_at=datetime(
                        2000 if failure == "expired" else 2099,
                        1,
                        1,
                        tzinfo=timezone.utc,
                    ),
                )
            )

    with disposable_database() as url:
        migrate(url, "head")
        asyncio.run(prepare(url))
        config = staff_config(url)
        with TestClient(create_app(config=config), base_url=ORIGIN) as client:
            client.cookies.set(COOKIE, token)
            assert client.get("/staff").status_code == 403
            page = client.get(
                "/staff", headers={"Accept": "text/html"}, follow_redirects=False
            )
            fragment = client.get("/staff", headers={"HX-Request": "true"})
            assert fragment.status_code == 403
            if failure == "expired":
                assert (
                    page.status_code == 303
                    and page.headers["location"] == "/staff/login"
                )
                assert fragment.headers["hx-redirect"] == "/staff/login"
            else:
                assert page.status_code == 403 and page.template.name == "error.html"
                assert "Access denied" in page.text and token not in page.text
                assert "hx-redirect" not in fragment.headers
                assert fragment.headers["hx-reswap"] == "none"
            assert (
                client.post(
                    "/staff/logout", data={"csrf": csrf_token(token)}
                ).status_code
                == 403
            )


def test_directory_migration_requires_explicit_grant() -> None:
    with disposable_database() as url:
        migrate(url, "0008_staff_access")
        legacy = """
            INSERT INTO platform_operators (username,password_hash,can_access_staff,disabled)
            VALUES ('existing','unused',true,false),
                   ('pending','unused',false,false),
                   ('disabled','unused',true,true)
        """
        asyncio.run(execute(url, legacy))
        assignments = """
            SELECT array_agg(o.username || '=' || p.code)
            FROM platform_operator_permissions a
            JOIN platform_operators o ON o.id = a.operator_id
            JOIN platform_permissions p ON p.id = a.permission_id
        """
        migrate(url, "head")
        assert asyncio.run(scalar(url, assignments)) == ["existing=staff.access"]
        migrate(url, "0008_staff_access", downgrade=True)
        grants = (
            "SELECT array_agg(can_access_staff ORDER BY id) FROM platform_operators"
        )
        assert asyncio.run(scalar(url, grants)) == [True, False, False]
        migrate(url, "head")
        assert asyncio.run(scalar(url, assignments)) == ["existing=staff.access"]


def test_organization_directory() -> None:
    path = "/staff/organizations"
    password = token_urlsafe()
    with disposable_database() as url:
        migrate(url, "head")
        assert asyncio.run(command(url, "create", password))
        with pytest.raises(ValueError):
            asyncio.run(command(url, "grant", permissions=("directory.view",)))
        assert asyncio.run(command(url, "grant", permissions=("staff.access",)))
        with TestClient(
            create_app(config=staff_config(url)),
            base_url=ORIGIN,
            follow_redirects=False,
        ) as client:
            assert client.get(path).status_code == 403
            login = client.post(
                "/staff/login",
                data={"username": "tester", "password": password},
                headers={"Origin": ORIGIN},
            )
            assert login.status_code == 303
            assert path not in client.get("/staff").text
            assert client.get(path + "?page=bad").status_code == 403
            assert asyncio.run(command(url, "grant", permissions=("directory.view",)))
            assert not asyncio.run(
                command(url, "grant", permissions=("directory.view",))
            )
            assert path in client.get("/staff").text
            empty = client.get(path)
            assert "No organizations yet." in empty.text
            assert "First page" not in empty.text
            asyncio.run(
                execute(
                    url,
                    """
                INSERT INTO organizations (name)
                SELECT 'Workspace ' || n FROM generate_series(1,20) AS n;
                INSERT INTO users (email,organization_id,is_owner,password_hash,google_sub)
                VALUES ('hidden@example.com',1,true,'secret-hash','private-sub');
            """,
                )
            )
            first = client.get(path)
            assert (
                first.status_code == 200
                and first.headers["cache-control"] == "no-store"
            )
            assert list(first.context["organizations"]) == [
                (n, f"Workspace {n}") for n in range(1, 21)
            ]
            assert 'rel="next"' not in first.text and 'rel="prev"' not in first.text
            assert all(
                value not in first.text
                for value in ("hidden@example.com", "secret-hash", "private-sub")
            )
            asyncio.run(
                execute(
                    url,
                    "INSERT INTO organizations(name) VALUES ('<script>unsafe</script>')",
                )
            )
            assert 'href="?page=2"' in client.get(path).text
            second = client.get(path + "?page=2")
            assert 'href="?page=1"' in second.text and 'rel="next"' not in second.text
            assert (
                "&lt;script&gt;unsafe" in second.text
                and "Workspace 20" not in second.text
            )
            beyond_last = client.get(path + "?page=3")
            assert beyond_last.status_code == 200
            assert "No organizations on this page." in beyond_last.text
            assert "First page" in beyond_last.text
            for value in ("", "0", "01", "-1", "2.0", "1&page=2", "1234567890", "abc"):
                rejected = client.get(path + "?page=" + value)
                assert rejected.status_code == 400 and "First page" in rejected.text
                assert "Invalid page." in rejected.text
                assert "Workspace 1" not in rejected.text
            assert client.post(path).status_code == 405
            assert asyncio.run(command(url, "revoke", permissions=("directory.view",)))
            assert not asyncio.run(
                command(url, "revoke", permissions=("directory.view",))
            )
            assert client.get(path).status_code == 403
            assert path not in client.get("/staff").text
            actions = asyncio.run(
                scalar(
                    url,
                    "SELECT array_agg(concat_ws(' ',action,permission_code) ORDER BY id) FROM staff_events",
                )
            )
            assert actions == [
                "create",
                "grant staff.access",
                "login",
                "grant directory.view",
                "revoke directory.view",
            ]
            assert asyncio.run(command(url, "grant", permissions=("directory.view",)))
            assert asyncio.run(command(url, "disable"))
            assert client.get(path).status_code == 403
            assert (
                asyncio.run(
                    scalar(
                        url, "SELECT EXISTS(SELECT FROM platform_operator_permissions)"
                    )
                )
                is False
            )


def test_staff_access_revocation_invalidates_sessions_after_regrant() -> None:
    with disposable_database() as url:
        migrate(url, "head")
        password = token_urlsafe()
        assert asyncio.run(command(url, "create", password))
        assert asyncio.run(
            command(url, "grant", permissions=("directory.view", "staff.access"))
        )
        with TestClient(
            create_app(config=staff_config(url)),
            base_url=ORIGIN,
            follow_redirects=False,
        ) as client:
            data = {"username": "tester", "password": password}
            assert (
                client.post(
                    "/staff/login", headers={"Origin": ORIGIN}, data=data
                ).status_code
                == 303
            )
            assert client.get("/staff/organizations").status_code == 200
            assert asyncio.run(command(url, "revoke", permissions=("staff.access",)))
            assert client.get("/staff/organizations").status_code == 403
            assert (
                client.post(
                    "/staff/login", headers={"Origin": ORIGIN}, data=data
                ).status_code
                == 401
            )
            assert asyncio.run(command(url, "grant", permissions=("staff.access",)))
            assert client.get("/staff").status_code == 403
            assert (
                client.post(
                    "/staff/login", headers={"Origin": ORIGIN}, data=data
                ).status_code
                == 303
            )
            assert client.get("/staff/organizations").status_code == 200
