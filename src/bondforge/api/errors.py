"""Error response models and exception handlers for the BondForge API."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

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


class CalendarNotFoundError(BondForgeError):  # type: ignore[misc]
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
) -> JSONResponse:
    """Create standardized JSON error response."""
    response = ErrorResponse(
        code=code,
        message=message,
        details=details,
        request_id=request_id,
    )
    envelope = ErrorEnvelope(error=response)
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json", exclude_none=True),
        headers={"X-Request-ID": request_id},
    )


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

    # Domain-specific exception handlers (subclass-specific first)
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
        # Map extrapolation errors to 422
        error_msg = str(exc).lower()
        if (
            "extrapolation" in error_msg
            or "discount factor must be finite and positive" in error_msg
        ):
            return _create_error_response(
                code="EXTRAPOLATION_ERROR",
                message="Curve extrapolation is not permitted",
                request_id=request_id,
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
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

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        # Map settlement before curve valuation date to 400 VALIDATION_ERROR
        if "settlement date before curve valuation date" in str(exc).lower():
            return _create_error_response(
                code="VALIDATION_ERROR",
                message="Settlement date before curve valuation date not supported",
                request_id=request_id,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        # Re-raise other ValueErrors as 500
        logger.exception("Unexpected ValueError", extra={"request_id": request_id})
        return _create_error_response(
            code="INTERNAL_ERROR",
            message="An unexpected error occurred",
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
