from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint

from chathat.localization.catalogs.ar import MESSAGES as AR
from chathat.localization.catalogs.en import MESSAGES as EN


async def localize(request: Request, call_next: RequestResponseEndpoint) -> Response:
    lang = "ar" if request.cookies.get("chathat_language") == "ar" else "en"
    messages = AR if lang == "ar" else EN

    def translate(key: str, default: str | None = None) -> str:
        section, _, name = key.partition(".")
        fallback = key if default is None else default
        return messages.get(section, {}).get(name, fallback)

    request.state.lang = lang
    request.state.translate = translate
    request.state.validation = messages["validation"]
    return await call_next(request)
