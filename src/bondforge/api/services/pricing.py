"""Pricing service for yield-based bond pricing API."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from bondforge.api.schemas.requests import BondInput, PricingRequest
from bondforge.instruments import Bond
from bondforge.pricing import price_bond


def _convert_bond_input(bond_input: BondInput) -> Bond:
    """Convert API BondInput to core Bond model."""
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


def _format_cash_flows(cash_flows: Any) -> list[dict[str, Any]]:
    """Convert core CashFlow objects to response dictionaries with string serialization."""
    formatted = []
    for cf in cash_flows:
        formatted.append(
            {
                "period": cf.period,
                "payment_date": cf.payment_date,
                "coupon_amount": str(cf.coupon_amount),
                "principal_amount": str(cf.principal_amount),
                "total_amount": str(cf.total_amount),
                "year_fraction": str(cf.year_fraction),
            }
        )
    return formatted


def calculate_pricing(
    request: PricingRequest,
    calendar_provider: Any,
) -> dict[str, Any]:
    """Calculate yield-based bond pricing.

    Args:
        request: Validated pricing request.
        calendar_provider: Calendar provider for calendar resolution.

    Returns:
        Dictionary representation of the pricing response.

    Raises:
        CalendarNotFoundError: If the requested calendar is not registered.
        BondValidationError: If bond input validation fails.
        InvalidCurrencyError: If currency is not supported.
        CalculationError: If pricing calculation fails.
    """
    # Resolve calendar
    calendar_code = request.bond.calendar
    calendar = calendar_provider.get(calendar_code)

    # Convert bond input to core Bond model
    bond = _convert_bond_input(request.bond)

    # Determine ex_coupon_days (request-level overrides bond-level)
    ex_coupon_days = request.ex_coupon_days
    if ex_coupon_days is None:
        ex_coupon_days = bond.ex_coupon_days

    # Invoke core pricing engine
    result = price_bond(
        bond=bond,
        settlement_date=request.settlement_date,
        yield_rate=Decimal(request.yield_rate),
        compounding=request.compounding,
        calendar=calendar,
        ex_coupon_days=ex_coupon_days,
    )

    # Build response
    cash_flows = _format_cash_flows(result.cash_flows)

    response: dict[str, Any] = {
        "bond_id": result.bond_id,
        "currency": result.currency,
        "settlement_date": result.settlement_date,
        "pricing_method": result.pricing_method,
        "clean_price": str(result.clean_price),
        "dirty_price": str(result.dirty_price),
        "accrued_interest": str(result.accrued_interest),
        "cash_flows": [
            {
                "period": cf["period"],
                "payment_date": cf["payment_date"],
                "coupon_amount": cf["coupon_amount"],
                "principal_amount": cf["principal_amount"],
                "total_amount": cf["total_amount"],
                "year_fraction": cf["year_fraction"],
            }
            for cf in cash_flows
        ],
    }

    return response
