from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from chathat.auth.routes import sessions
from chathat.organizations.routes import dashboard


def install_validation_error_handler(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # FastAPI's default errors can include submitted passwords and tokens.
        if request.scope.get("endpoint") in (
            sessions.register,
            sessions.login,
            dashboard.redeem_invitation,
        ):
            return JSONResponse(
                status_code=422,
                content={"detail": "Invalid account input"},
                headers={"Cache-Control": "no-store"},
            )
        return await request_validation_exception_handler(request, exc)
