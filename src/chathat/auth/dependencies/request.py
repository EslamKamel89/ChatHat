from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from chathat.auth.dependencies.identity import Identity, IdentityDependency
from chathat.auth.services.authentication import csrf_token
from chathat.core.utils.debug import pr


def require_auth_request_header(request: Request) -> None:
    if request.headers.get("X-ChatHat-Request") != "1":
        pr("Required request header missing or invalid", "auth.request.rejected")
        raise HTTPException(status_code=403, detail="Request header required")


RequireAuthRequestHeaderDependency = Annotated[
    None, Depends(require_auth_request_header)
]


def require_csrf(request: Request, identity: IdentityDependency) -> Identity:
    provided = request.headers.get("X-CSRF-Token", "").encode("utf-8")
    expected = csrf_token(identity.token).encode("ascii")

    if not compare_digest(provided, expected):
        pr("CSRF token missing or mismatched", "auth.csrf.rejected")
        raise HTTPException(status_code=403, detail="Invalid CSRF token")

    return identity


CsrfProtectedIdentity = Annotated[Identity, Depends(require_csrf)]
