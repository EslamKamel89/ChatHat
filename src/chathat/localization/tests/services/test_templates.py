from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jinja2 import Environment, nodes

from chathat.localization.catalogs.ar import MESSAGES as AR
from chathat.localization.catalogs.en import MESSAGES as EN
from chathat.main import create_app


def test_translation_keys_match() -> None:
    assert AR.keys() == EN.keys()
    for section, messages in EN.items():
        assert AR[section].keys() == messages.keys(), section
        assert not set(messages).intersection(dir(dict)), section
        for key, text in messages.items():
            assert text.strip() and AR[section][key].strip()
            assert text != AR[section][key], (section, key)


def test_literal_template_keys_exist_in_both_catalogs() -> None:
    root = Path(__file__).resolve().parents[3]
    environment = Environment()
    templates = list(root.glob("*/templates/**/*.html"))
    assert templates
    for template in templates:
        tree = environment.parse(template.read_text(encoding="utf-8"))
        for call in tree.find_all(nodes.Call):
            if not isinstance(call.node, nodes.Name) or call.node.name != "__":
                continue
            key = call.args[0]
            if isinstance(key, nodes.Const):
                section, _, name = key.value.partition(".")
                for catalog in (EN, AR):
                    assert name in catalog.get(section, {}), (
                        template,
                        call.lineno,
                        key.value,
                    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.delenv("CHATHAT_DATABASE_URL", raising=False)
    with TestClient(create_app()) as client:
        yield client


@pytest.mark.parametrize(
    "cookie, expected",
    [
        ("", "en"),
        ("chathat_language=ar", "ar"),
        ("chathat_language=en", "en"),
        ("chathat_language=ar-EG", "en"),
        ("chathat_language=unsupported", "en"),
        ("unrelated=ar", "en"),
    ],
)
def test_language_uses_only_supported_cookie(
    client: TestClient, cookie: str, expected: str
) -> None:
    page = client.get(
        "/staff/login", headers={"Cookie": cookie, "Accept-Language": "ar-EG"}
    )
    messages = AR if expected == "ar" else EN
    direction = "rtl" if expected == "ar" else "ltr"
    assert page.status_code == 200
    assert f'lang="{expected}"' in page.text
    assert f'dir="{direction}"' in page.text
    assert messages["staff"]["login"] in page.text
    assert page.context["request"].state.validation == messages["validation"]


def test_translation_is_request_scoped_and_preserves_dotted_keys(
    client: TestClient,
) -> None:
    client.cookies.set("chathat_language", "ar")
    arabic = client.get("/staff/login").context["request"].state.translate
    client.cookies.set("chathat_language", "en")
    english = client.get("/staff/login").context["request"].state.translate

    assert arabic("permissions.members.read") == AR["permissions"]["members.read"]
    assert english("permissions.members.read") == EN["permissions"]["members.read"]
    assert arabic("staff.unknown") == "staff.unknown"
    assert english("presets.Unknown", "Unknown") == "Unknown"
