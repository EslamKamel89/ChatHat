from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from chathat.localization.catalogs.ar import MESSAGES as AR
from chathat.localization.catalogs.en import MESSAGES as EN


def catalog(request: Request) -> tuple[str, dict[str, dict[str, str]]]:
    if request.cookies.get("chathat_language") == "ar":
        return "ar", AR
    return "en", EN


def language_context(request: Request) -> dict[str, object]:
    lang, messages = catalog(request)
    return {"lang": lang, "t": messages}


def localized_templates(directory: Path | None = None) -> Jinja2Templates:
    shared = Path(__file__).resolve().parents[2] / "core" / "templates"
    return Jinja2Templates(
        directory=[directory, shared] if directory else [shared],
        context_processors=[language_context],
    )
