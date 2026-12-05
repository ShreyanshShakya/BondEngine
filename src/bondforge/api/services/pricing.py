"""Pricing service for bond pricing API (yield-based and curve-based)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from decimal import Decimal

from pydantic import ValidationError

from bondforge.api.dependencies import CalendarProvider
from bondforge.api.errors import CalendarNotFoundError
from bondforge.api.schemas.requests import (
    BatchPricingRequest,
    BondInput,
    CurveBatchPricingRequest,
    CurvePricingRequest,
    PricingRequest,
)
from bondforge.api.schemas.responses import (
    BatchFieldError,
    BatchItemError,
    BatchPricingItemResponse,
    BatchPricingResponse,
    BatchPricingSummary,
    CashFlowResponse,
    PricingResponse,
)
from bondforge.exceptions import (
    BondValidationError,
    CalculationError,
    InvalidCurrencyError,
    UnsupportedCurrencyError,
)
from bondforge.instruments import Bond
from bondforge.market_data import CurveRegistry
from bondforge.market_data.errors import (
    CurveError,
    CurveNotFoundError,
    CurveValidationError,
    ExtrapolationError,
)
from bondforge.pricing import price_bond, price_bond_from_curve

logger = logging.getLogger(__name__)


def _convert_bond_input(bond_input: BondInput) -> Bond:
    """Convert a validated API bond specification to the core Bond model."""
    return Bond(
        bond_id=bond_input.bond_id,
        instrument_type=bond_input.instrument_type,
        face_value=Decimal(bond_input.face_value),
        coupon_rate=Decimal(bond_input.coupon_rate),
        issue_date=bond_input.issue_date,
        maturity_date=bond_input.maturity_date,
        coupon_frequency=bond_input.coupon_frequency,
        day_count=bond_input.day_count,
        business_day_convention=bond_input.business_day_convention,
        calendar=bond_input.calendar,
        currency=bond_input.currency,
        first_coupon_date=bond_input.first_coupon_date,
        last_coupon_date=bond_input.last_coupon_date,
        end_of_month_rule=bond_input.end_of_month_rule,
        stub_convention=bond_input.stub_convention,
        ex_coupon_days=bond_input.ex_coupon_days,
        ex_coupon_convention=bond_input.ex_coupon_convention,
        generation_mode=bond_input.generation_mode,
    )


def calculate_pricing(
    request: PricingRequest,
    calendar_provider: CalendarProvider,
) -> PricingResponse:
    """Calculate pricing by delegating all financial logic to the core engine."""
    calendar = calendar_provider.get(request.bond.calendar)
    bond = _convert_bond_input(request.bond)

    ex_coupon_days = (
        bond.ex_coupon_days if request.ex_coupon_days is None else request.ex_coupon_days
    )

    result = price_bond(
        bond=bond,
        settlement_date=request.settlement_date,
        yield_rate=Decimal(request.yield_rate),
        compounding=request.compounding,
        calendar=calendar,
        ex_coupon_days=ex_coupon_days,
    )

    cash_flows = [
        CashFlowResponse(
            period=cash_flow.period,
            payment_date=cash_flow.payment_date,
            coupon_amount=str(cash_flow.coupon_amount),
            principal_amount=str(cash_flow.principal_amount),
            total_amount=str(cash_flow.total_amount),
            year_fraction=str(cash_flow.year_fraction),
        )
        for cash_flow in result.cash_flows
    ]

    return PricingResponse(
        bond_id=result.bond_id,
        currency=result.currency,
        settlement_date=result.settlement_date,
        pricing_method=result.pricing_method,
        clean_price=str(result.clean_price),
        dirty_price=str(result.dirty_price),
        accrued_interest=str(result.accrued_interest),
        cash_flows=cash_flows,
    )


def calculate_curve_pricing(
    request: CurvePricingRequest,
    calendar_provider: CalendarProvider,
    curve_registry: CurveRegistry,
) -> PricingResponse:
    """Calculate curve-based bond pricing by delegating to the core engine.

    Args:
        request: Validated curve pricing request.
        calendar_provider: Calendar provider for calendar resolution.
        curve_registry: Curve registry for curve resolution.

    Returns:
        PricingResponse with pricing results.

    Raises:
        CalendarNotFoundError: If the requested calendar is not registered.
        CurveNotFoundError: If the requested curve is not registered.
        BondValidationError: If bond input validation fails.
        InvalidCurrencyError: If currency is not supported or mismatches curve.
        CalculationError: If pricing calculation fails.
    """
    # Resolve calendar
    calendar = calendar_provider.get(request.bond.calendar)

    # Convert bond input to core Bond model
    bond = _convert_bond_input(request.bond)

    # Determine ex_coupon_days (request-level overrides bond-level)
    ex_coupon_days = (
        request.ex_coupon_days if request.ex_coupon_days is not None else bond.ex_coupon_days
    )

    # Invoke core curve pricing engine
    result = price_bond_from_curve(
        bond=bond,
        settlement_date=request.settlement_date,
        discount_curve_id=request.curve_id,
        curve_registry=curve_registry,
        calendar=calendar,
        ex_coupon_days=ex_coupon_days,
    )

    # Build response using the same CashFlowResponse model
    cash_flows = [
        CashFlowResponse(
            period=cash_flow.period,
            payment_date=cash_flow.payment_date,
            coupon_amount=str(cash_flow.coupon_amount),
            principal_amount=str(cash_flow.principal_amount),
            total_amount=str(cash_flow.total_amount),
            year_fraction=str(cash_flow.year_fraction),
        )
        for cash_flow in result.cash_flows
    ]

    return PricingResponse(
        bond_id=result.bond_id,
        currency=result.currency,
        settlement_date=result.settlement_date,
        pricing_method=result.pricing_method,
        clean_price=str(result.clean_price),
        dirty_price=str(result.dirty_price),
        accrued_interest=str(result.accrued_interest),
        discount_curve_id=result.discount_curve_id,
        cash_flows=cash_flows,
    )


def _calculate_batch[RequestT: (PricingRequest, CurvePricingRequest)](
    request: BatchPricingRequest | CurveBatchPricingRequest,
    request_model: type[RequestT],
    calculate_item: Callable[[RequestT], PricingResponse],
) -> BatchPricingResponse:
    """Run independently validated items through a selected pricing service."""
    items: list[BatchPricingItemResponse] = []
    succeeded = 0
    validation_errors = 0
    calculation_errors = 0

    for index, raw_item in enumerate(request.requests):
        try:
            pricing_request = request_model.model_validate(raw_item)
        except ValidationError as exc:
            validation_errors += 1
            field_errors = [
                BatchFieldError(
                    field=".".join(str(part) for part in error.get("loc", ())),
                    message=str(error.get("msg", "Invalid request item")),
                )
                for error in exc.errors()
            ]
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="VALIDATION",
                        code="VALIDATION_ERROR",
                        message="Batch item validation failed",
                        field_errors=field_errors,
                    ),
                )
            )
            continue

        # Keep calculation and response construction outside the request-validation
        # boundary: a ValidationError raised here is an internal calculation failure.
        try:
            result = calculate_item(pricing_request)
        except CalendarNotFoundError:
            validation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="VALIDATION",
                        code="CALENDAR_NOT_FOUND",
                        message="Requested calendar was not found",
                    ),
                )
            )
        except CurveNotFoundError:
            validation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="VALIDATION",
                        code="CURVE_NOT_FOUND",
                        message="Requested curve was not found",
                    ),
                )
            )
        except CurveValidationError:
            validation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="VALIDATION",
                        code="CURVE_VALIDATION_ERROR",
                        message="Curve validation failed",
                    ),
                )
            )
        except (BondValidationError, InvalidCurrencyError, UnsupportedCurrencyError):
            validation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="VALIDATION",
                        code="VALIDATION_ERROR",
                        message="Bond input validation failed",
                    ),
                )
            )
        except ExtrapolationError:
            calculation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="CALCULATION",
                        code="EXTRAPOLATION_ERROR",
                        message="Curve extrapolation is not permitted",
                    ),
                )
            )
        except CurveError:
            calculation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="CALCULATION",
                        code="CURVE_ERROR",
                        message="A curve calculation failed",
                    ),
                )
            )
        except CalculationError:
            calculation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="CALCULATION",
                        code="CALCULATION_ERROR",
                        message="A financial calculation failed",
                    ),
                )
            )
        except Exception:
            logger.exception("Unexpected batch pricing failure", extra={"item_index": index})
            calculation_errors += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="FAILED",
                    error=BatchItemError(
                        category="CALCULATION",
                        code="INTERNAL_ERROR",
                        message="An unexpected error occurred",
                    ),
                )
            )
        else:
            succeeded += 1
            items.append(
                BatchPricingItemResponse(
                    index=index,
                    status="SUCCESS",
                    result=result,
                )
            )

    total = len(request.requests)
    failed = total - succeeded
    return BatchPricingResponse(
        results=items,
        summary=BatchPricingSummary(
            total=total,
            succeeded=succeeded,
            failed=failed,
            validation_errors=validation_errors,
            calculation_errors=calculation_errors,
        ),
    )


def calculate_batch_pricing(
    request: BatchPricingRequest,
    calendar_provider: CalendarProvider,
) -> BatchPricingResponse:
    """Calculate an ordered batch of yield-based bond prices."""
    return _calculate_batch(
        request,
        PricingRequest,
        lambda item: calculate_pricing(item, calendar_provider),
    )


def calculate_curve_batch_pricing(
    request: CurveBatchPricingRequest,
    calendar_provider: CalendarProvider,
    curve_registry: CurveRegistry,
) -> BatchPricingResponse:
    """Calculate an ordered batch of curve-based bond prices."""
    return _calculate_batch(
        request,
        CurvePricingRequest,
        lambda item: calculate_curve_pricing(item, calendar_provider, curve_registry),
    )
