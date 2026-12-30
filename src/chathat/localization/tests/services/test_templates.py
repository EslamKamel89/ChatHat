import pytest
from fastapi import Request

from chathat.localization.catalogs.ar import MESSAGES as AR
from chathat.localization.catalogs.en import MESSAGES as EN
from chathat.localization.services.templates import language_context


def test_translation_keys_match() -> None:
    assert AR.keys() == EN.keys()
    for section, messages in EN.items():
        assert AR[section].keys() == messages.keys(), section
        assert not set(messages).intersection(dir(dict)), section
        for key, text in messages.items():
            assert text.strip() and AR[section][key].strip()
            assert text != AR[section][key], (section, key)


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
def test_language_uses_only_supported_cookie(cookie: str, expected: str) -> None:
    request = Request(
        {
            "type": "http",
            "headers": [(b"cookie", cookie.encode()), (b"accept-language", b"ar-EG")],
        }
    )
    context = language_context(request)
    assert context["lang"] == expected
    assert context["t"] == (AR if expected == "ar" else EN)
