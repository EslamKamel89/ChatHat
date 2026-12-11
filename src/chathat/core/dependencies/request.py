from typing import Annotated

from fastapi import Depends, HTTPException, Request
from chathat.core.utils.debug import pr


def require_json(request: Request) -> None:
    media_type = request.headers.get("Content-Type", "").partition(";")[0]
    if media_type.strip().lower() != "application/json":
        pr("Expected application/json", "request.content_type.rejected")
        raise HTTPException(status_code=415, detail="JSON required")


RequireJsonDependency = Annotated[None, Depends(require_json)]
