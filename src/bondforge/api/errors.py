"""Error response models and exception handlers for the BondForge API."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from bondforge.calendars import CalendarDataRangeError
from bondforge.exceptions import (
    BondForgeError,
    BondValidationError,
    CalculationError,
    ConfigurationError,
    InvalidCurrencyError,
    UnsupportedCurrencyError,
)
from bondforge.market_data.errors import (
    CurveError,
    CurveNotFoundError,
    CurveValidationError,
    ExtrapolationError,
)


class FieldError(BaseModel):
    """Individual field validation error."""

    model_config = ConfigDict(extra="forbid")

    field: str = Field(..., description="Dot-separated field path")
    message: str = Field(..., description="Human-readable error message")


class ErrorDetail(BaseModel):
    """Structured error details."""

    model_config = ConfigDict(extra="forbid")

    field_errors: list[FieldError] | None = Field(
        default=None, description="Field-level validation errors"
    )

    # Additional structured context for non-validation errors
    # Keys are context-specific and documented per error code
    context: dict[str, Any] | None = Field(
        default=None, description="Additional structured error context"
    )


class ErrorResponse(BaseModel):
    """Standardized error response envelope."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error message")
    details: ErrorDetail | None = Field(default=None, description="Structured error details")
    request_id: str = Field(..., description="Request correlation ID")


class ErrorEnvelope(BaseModel):
    """Top-level error response wrapper."""

    model_config = ConfigDict(extra="forbid")

    error: ErrorResponse


# --- API-level exceptions ---


class CalendarNotFoundError(BondForgeError):
    """Raised when a requested calendar is not registered."""

    def __init__(self, code: str) -> None:
        super().__init__(f"Calendar not found: {code}")
        self.code = code


# --- Exception mappings ---


def _extract_field_path(loc: tuple[Any, ...]) -> str:
    """Convert Pydantic error location tuple to dot-separated field path."""
    return ".".join(str(part) for part in loc if part != "body")


def _transform_validation_errors(exc: RequestValidationError, request_id: str) -> ErrorResponse:
    """Transform FastAPI validation errors into standardized format."""
    field_errors = []
    for error in exc.errors():
        loc = error.get("loc", ())
        field = _extract_field_path(loc)
        msg = error.get("msg", "Validation error")
        field_errors.append(FieldError(field=field, message=msg))

    return ErrorResponse(
        code="VALIDATION_ERROR",
        message="Request validation failed",
        details=ErrorDetail(field_errors=field_errors),
        request_id=request_id,
    )


def _create_error_response(
    code: str,
    message: str,
    request_id: str,
    status_code: int,
    details: ErrorDetail | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Create standardized JSON error response."""
    response = ErrorResponse(
        code=code,
        message=message,
        details=details,
        request_id=request_id,
    )
    envelope = ErrorEnvelope(error=response)
    response_headers = dict(headers or {})
    response_headers["X-Request-ID"] = request_id
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json", exclude_none=True),
        headers=response_headers,
    )


_HTTP_ERROR_MESSAGES: dict[int, tuple[str, str]] = {
    status.HTTP_400_BAD_REQUEST: ("BAD_REQUEST", "Request could not be processed"),
    status.HTTP_401_UNAUTHORIZED: ("UNAUTHORIZED", "Authentication is required"),
    status.HTTP_403_FORBIDDEN: ("FORBIDDEN", "Request is not permitted"),
    status.HTTP_404_NOT_FOUND: ("NOT_FOUND", "Requested resource was not found"),
    status.HTTP_405_METHOD_NOT_ALLOWED: ("METHOD_NOT_ALLOWED", "HTTP method is not allowed"),
    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE: ("REQUEST_TOO_LARGE", "Request body is too large"),
    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: ("UNSUPPORTED_MEDIA_TYPE", "Unsupported media type"),
    status.HTTP_429_TOO_MANY_REQUESTS: ("RATE_LIMITED", "Too many requests"),
}

logger = logging.getLogger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Register all exception handlers on the FastAPI application."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        response = _transform_validation_errors(exc, request_id)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ErrorEnvelope(error=response).model_dump(mode="json", exclude_none=True),
            headers={"X-Request-ID": request_id},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Normalize framework/route HTTP errors without exposing arbitrary detail text."""
        request_id = getattr(request.state, "request_id", "unknown")
        code, message = _HTTP_ERROR_MESSAGES.get(
            exc.status_code,
            (
                "HTTP_ERROR" if 400 <= exc.status_code < 500 else "INTERNAL_ERROR",
                "Request could not be processed"
                if 400 <= exc.status_code < 500
                else "An unexpected error occurred",
            ),
        )
        return _create_error_response(
            code=code,
            message=message,
            request_id=request_id,
            status_code=exc.status_code,
            headers=exc.headers,
        )

    # Domain-specific exception handlers (subclass-specific first)

    @app.exception_handler(CalendarDataRangeError)
    async def calendar_data_range_handler(
        request: Request, exc: CalendarDataRangeError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CALENDAR_DATA_OUT_OF_RANGE",
            message="Requested date is outside the bundled calendar data coverage",
            request_id=request_id,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    @app.exception_handler(CalendarNotFoundError)
    async def calendar_not_found_handler(
        request: Request, exc: CalendarNotFoundError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CALENDAR_NOT_FOUND",
            message="Requested calendar was not found",
            request_id=request_id,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    @app.exception_handler(InvalidCurrencyError)
    async def invalid_currency_handler(request: Request, exc: InvalidCurrencyError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="INVALID_CURRENCY",
            message="Currency code must contain exactly three ASCII letters",
            request_id=request_id,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(BondValidationError)
    async def bond_validation_handler(request: Request, exc: BondValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="VALIDATION_ERROR",
            message="Bond input validation failed",
            request_id=request_id,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(UnsupportedCurrencyError)
    async def unsupported_currency_handler(
        request: Request, exc: UnsupportedCurrencyError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="UNSUPPORTED_CURRENCY",
            message="Currency is not supported",
            request_id=request_id,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(CurveNotFoundError)
    async def curve_not_found_handler(request: Request, exc: CurveNotFoundError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CURVE_NOT_FOUND",
            message="Requested curve was not found",
            request_id=request_id,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    @app.exception_handler(CurveValidationError)
    async def curve_validation_handler(request: Request, exc: CurveValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CURVE_VALIDATION_ERROR",
            message="Curve input failed validation",
            request_id=request_id,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(ExtrapolationError)
    async def extrapolation_handler(request: Request, exc: ExtrapolationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="EXTRAPOLATION_ERROR",
            message="Curve extrapolation is not permitted",
            request_id=request_id,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    @app.exception_handler(CurveError)
    async def curve_error_handler(request: Request, exc: CurveError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CURVE_ERROR",
            message="Curve operation failed",
            request_id=request_id,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    @app.exception_handler(CalculationError)
    async def calculation_error_handler(request: Request, exc: CalculationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CALCULATION_ERROR",
            message="A financial calculation failed",
            request_id=request_id,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    @app.exception_handler(ConfigurationError)
    async def configuration_error_handler(
        request: Request, exc: ConfigurationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="CONFIGURATION_ERROR",
            message="Internal configuration error",
            request_id=request_id,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # Catch-all for base BondForgeError (parent class)
    @app.exception_handler(BondForgeError)
    async def bondforge_error_handler(request: Request, exc: BondForgeError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return _create_error_response(
            code="INTERNAL_ERROR",
            message="An internal error occurred",
            request_id=request_id,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # Catch-all for unexpected exceptions
    @app.exception_handler(Exception)
    async def unexpected_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        logger.exception(
            "Unexpected exception",
            extra={"request_id": request_id},
        )
        return _create_error_response(
            code="INTERNAL_ERROR",
            message="An unexpected error occurred",
            request_id=request_id,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
