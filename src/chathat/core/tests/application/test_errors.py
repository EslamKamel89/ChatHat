import os

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from chathat.core.settings.config import Config
from chathat.main import create_app

HTML = {"Accept": "text/html"}
HTMX = {**HTML, "HX-Request": "true"}


@pytest.fixture(params=[False, True])
def app(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> FastAPI:
    for name in tuple(os.environ):
        if name.startswith("CHATHAT_"):
            monkeypatch.delenv(name)
    return create_app(config=Config(environment="test", debug=request.param))


def test_browser_errors_preserve_status_headers_and_recovery(app: FastAPI) -> None:
    with TestClient(app) as client:
        for path, status, recovery, label in (
            ("/missing?secret=private-value", 404, "/", "Go to the home page"),
            ("/dashboard/view", 503, "/dashboard/view", "Back to the dashboard"),
            ("/staff/unknown", 404, "/staff/login", "Staff sign-in"),
            ("/auth/google/unknown", 404, "/sign-in", "Sign in"),
        ):
            page = client.get(path, headers=HTML)
            assert page.status_code == status
            assert page.template.name == "error.html"
            assert page.headers["cache-control"] == "no-store"
            assert page.headers["referrer-policy"] == "no-referrer"
            assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
            assert f'href="{recovery}"' in page.text
            assert label in page.text
            assert str(status) in page.text and "private-value" not in page.text
            assert page.text.count("data-language-toggle") == 1
            assert page.text.count("data-theme-toggle") == 1
        wrong_method = client.post("/sign-in", headers=HTML)
        assert wrong_method.status_code == 405
        assert "GET" in wrong_method.headers["allow"]
        assert 'data-reload-url="/"' in wrong_method.text
        client.cookies.set("chathat_language", "ar")
        arabic = client.get("/missing", headers=HTML)
        assert 'dir="rtl"' in arabic.text and "الصفحة غير موجودة" in arabic.text
        assert "Page not found" not in arabic.text
        assert client.get("/missing").json() == {"detail": "Not Found"}
        assert client.get("/organizations/me", headers=HTML).json() == {
            "detail": "Database unavailable"
        }


def test_html_and_htmx_do_not_expose_unrecognized_details(app: FastAPI) -> None:
    @app.get("/denied")
    async def denied() -> None:
        raise HTTPException(403, detail="private-value")

    with TestClient(app) as client:
        page = client.get("/denied", headers=HTML)
        assert page.status_code == 403
        assert "Access denied" in page.text and "private-value" not in page.text
        client.cookies.set("chathat_language", "ar")
        fragment = client.get("/denied", headers=HTMX)
        assert fragment.status_code == 403
        assert fragment.headers["hx-reswap"] == "none"
        assert fragment.headers["cache-control"] == "no-store"
        assert fragment.json() == {"detail": "تعذر إكمال الطلب. حاول مجددًا."}


def test_unexpected_exceptions_are_safe_in_every_response_mode(app: FastAPI) -> None:
    @app.get("/failure")
    async def failure() -> None:
        raise RuntimeError("private-value")

    with TestClient(app, raise_server_exceptions=False) as client:
        client.cookies.set("chathat_language", "ar")
        page = client.get("/failure", headers=HTML)
        assert page.status_code == 500
        assert "حدث خطأ" in page.text and 'dir="rtl"' in page.text
        fragment = client.get("/failure", headers=HTMX)
        assert fragment.headers["hx-reswap"] == "none"
        assert fragment.json() == {"detail": "تعذر إكمال الطلب. حاول مجددًا."}
        api = client.get("/failure")
        assert api.json() == {"detail": "Internal Server Error"}
        for response in (page, fragment, api):
            assert response.status_code == 500
            assert (
                "private-value" not in response.text
                and "Traceback" not in response.text
            )
            assert response.headers["cache-control"] == "no-store"
