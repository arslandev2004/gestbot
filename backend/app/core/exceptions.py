"""Application errors with stable codes, and the single error response shape.

Messages here reach the browser, so they never contain paths or internal text.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import log
from app.schemas.common import ErrorBody, ErrorResponse


class AppError(Exception):
    code = "INTERNAL_ERROR"
    status = 500
    message = "Something went wrong."

    def __init__(self, message: str | None = None, details: dict | None = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.details = details


class ModelUnavailable(AppError):
    code, status, message = "MODEL_UNAVAILABLE", 503, "The recognition model is not available."


class ModelVerificationFailed(AppError):
    code, status = "MODEL_VERIFICATION_FAILED", 503
    message = "The recognition model did not pass verification."


class CameraUnavailable(AppError):
    code, status, message = "CAMERA_UNAVAILABLE", 503, "The camera is not available."


class SandboxUnavailable(AppError):
    code, status, message = "SANDBOX_UNAVAILABLE", 503, "The secure sandbox is not available."


class RecognitionFailed(AppError):
    code, status, message = "RECOGNITION_FAILED", 500, "Recognition failed."


class InvalidCommand(AppError):
    code, status, message = "INVALID_COMMAND", 400, "That command is not valid."


class InvalidStateTransition(AppError):
    code, status = "INVALID_STATE_TRANSITION", 409
    message = "The robot cannot do that in its current state."


class SessionActive(AppError):
    code, status = "SESSION_ACTIVE", 409
    message = "A camera session is already running."


class AuthenticationFailed(AppError):
    code, status, message = "AUTHENTICATION_FAILED", 401, "A valid access token is required."


HTTP_CODES = {404: ("NOT_FOUND", "There is no such resource."),
              405: ("METHOD_NOT_ALLOWED", "That method is not allowed here.")}


def error_response(status: int, code: str, message: str, details: dict | None = None,
                   headers: dict | None = None) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(body.model_dump(mode="json"), status_code=status, headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def application_error(request: Request, error: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if error.status == 401 else None
        return error_response(error.status, error.code, error.message, error.details, headers)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        code, message = HTTP_CODES.get(error.status_code, ("HTTP_ERROR", "The request failed."))
        return error_response(error.status_code, code, message, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        fields = sorted({".".join(str(part) for part in item["loc"]) for item in error.errors()})
        return error_response(422, "VALIDATION_ERROR", "The request is not valid.",
                              {"fields": fields})  # names only, never the sent values

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception):
        log("unhandled_error", logging.ERROR, exc_info=True, path=request.url.path)
        return error_response(500, AppError.code, AppError.message)
