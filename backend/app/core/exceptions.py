"""Sanitized API exceptions; raw details belong in neither responses nor logs."""

import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import correlation_id


def error_response(code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message, "correlation_id": correlation_id.get()}},
        status_code=status,
    )


async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    return error_response("invalid_request", "Request validation failed.", 422)


async def http_error(request: Request, error: HTTPException) -> JSONResponse:
    return error_response("http_error", "Request could not be completed.", error.status_code)


async def internal_error(request: Request, error: Exception) -> JSONResponse:
    logging.getLogger("calpilot").error("request_failed")
    return error_response("internal_error", "An internal error occurred.", 500)
