"""Pricing service for bond pricing API (yield-based and curve-based)."""

from __future__ import annotations

from decimal import Decimal

from bondforge.api.dependencies import CalendarProvider
from bondforge.api.schemas.requests import BondInput, CurvePricingRequest, PricingRequest
from bondforge.api.schemas.responses import CashFlowResponse, PricingResponse
from bondforge.instruments import Bond
from bondforge.market_data import CurveRegistry
from bondforge.pricing import price_bond, price_bond_from_curve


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

    # Resolve curve from registry (raises CurveNotFoundError if not found)
    curve_registry.get(request.curve_id)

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
