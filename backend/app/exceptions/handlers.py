import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)  # Import Starlette's HTTPException

from app.core.logging import request_id_var
from app.exceptions.http_exceptions import BaseCustomError
from app.middlewares.logging import REQUEST_ID_HEADER
from app.utils.response import create_response

logger = logging.getLogger(__name__)


def log_validation_failure(errors: list) -> None:
    # Field locations only: the rejected values may be passwords or personal data.
    fields = [".".join(str(part) for part in error["loc"]) for error in errors]
    logger.info(
        "validation failed: %s",
        ", ".join(fields),
        extra={"event": "validation_failed", "fields": fields},
    )


def add_exception_handlers(app: FastAPI) -> None:
    """Add exception handlers to the FastAPI application."""

    # Add handler for Starlette's HTTPException (handles non-existent routes)
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(_request: Request, exc: StarletteHTTPException):
        """Handle HTTP exceptions including 404 Not Found for routes"""
        return create_response(
            success=False,
            message=str(exc.detail),
            errors=[str(exc.detail)],
            error_code="NOT_FOUND"
            if exc.status_code == status.HTTP_404_NOT_FOUND
            else f"HTTP_ERROR_{exc.status_code}",
            status_code=exc.status_code,
        )

    @app.exception_handler(ValidationError)
    async def validation_exception_handler(_request: Request, exc: ValidationError):
        """Handle Pydantic validation errors"""
        log_validation_failure(exc.errors())
        errors = [
            f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}" for err in exc.errors()
        ]
        return create_response(
            success=False,
            message="Validation error",
            errors=errors,
            error_code="VALIDATION_ERROR",  # Custom error code for validation errors
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(_request: Request, exc: RequestValidationError):
        """Handle FastAPI request validation errors"""
        log_validation_failure(list(exc.errors()))
        errors = [
            f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}" for err in exc.errors()
        ]
        return create_response(
            success=False,
            message="Validation error",
            errors=errors,
            error_code="VALIDATION_ERROR",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,  # This is FastAPI's default for validation
        )

    @app.exception_handler(BaseCustomError)  # Handle all custom errors with one handler
    async def custom_exception_handler(_request: Request, exc: BaseCustomError):
        """Handle all custom exceptions"""
        response = create_response(
            success=False,
            message=exc.detail,
            errors=[exc.detail],
            error_code=getattr(exc, "error_code", None),
            status_code=exc.status_code,
        )

        # Add headers if they exist (for UnauthorizedError)
        headers = getattr(exc, "headers", None)
        if headers:
            for key, value in headers.items():
                response.headers[key] = value

        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        """Handle unhandled exceptions"""
        logger.error(
            "unhandled %s on %s %s",
            type(exc).__name__,
            request.method,
            request.url.path,
            exc_info=exc,
            extra={"event": "unhandled_exception"},
        )
        response = create_response(
            success=False,
            message="Internal server error",
            errors=["Internal server error"],
            error_code="INTERNAL_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
        # This handler runs outside the logging middleware, so it adds the header itself.
        response.headers[REQUEST_ID_HEADER] = request_id_var.get()
        return response
