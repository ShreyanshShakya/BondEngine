"""Analytics service for yield solving and bond analytics API."""

from __future__ import annotations

from decimal import Decimal

from bondforge.analytics import (
    AnalyticsResult,
    SensitivityResult,
    YieldResult,
    calculate_analytics,
    solve_yield,
)
from bondforge.api.dependencies import CalendarProvider
from bondforge.api.schemas.requests import AnalyticsRequest, BondInput, YieldSolverRequest
from bondforge.api.schemas.responses import (
    AnalyticsResponse,
    ElasticityResponse,
    SensitivityResponse,
    YieldSolverResponse,
)
from bondforge.demand import DemandElasticityParameters
from bondforge.instruments import Bond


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


def _convert_sensitivity_result(sensitivity: SensitivityResult) -> SensitivityResponse:
    """Convert core SensitivityResult to API response model."""
    return SensitivityResponse(
        base_price=str(sensitivity.base_price),
        shocked_prices={k: str(v) for k, v in sensitivity.shocked_prices.items()},
        price_changes={k: str(v) for k, v in sensitivity.price_changes.items()},
        dv01=str(sensitivity.dv01),
        convexity_adjustment=str(sensitivity.convexity_adjustment),
    )


def calculate_yield_solver(
    request: YieldSolverRequest,
    calendar_provider: CalendarProvider,
) -> YieldSolverResponse:
    """Calculate yield to maturity from market dirty price by delegating to the core engine.

    Args:
        request: Validated yield solver request.
        calendar_provider: Calendar provider for calendar resolution.

    Returns:
        YieldSolverResponse with solved yield and solver status.

    Raises:
        CalendarNotFoundError: If the requested calendar is not registered.
        BondValidationError: If bond input validation fails.
        InvalidCurrencyError: If currency is not supported.
        ValueError: If validation fails (domain, bounds, finite checks).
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

    # Invoke core yield solver
    result: YieldResult = solve_yield(
        bond=bond,
        settlement_date=request.settlement_date,
        market_dirty_price=Decimal(request.market_dirty_price),
        compounding=request.compounding,
        calendar=calendar,
        initial_guess=request.initial_guess,
        abs_tol=request.abs_tolerance,
        rel_tol=request.rel_tolerance,
        max_iter=request.max_iterations,
        ex_coupon_days=ex_coupon_days,
    )

    # Build response - always return the core's best estimate and residual
    # regardless of convergence status
    return YieldSolverResponse(
        yield_rate=str(result.yield_rate),
        compounding=result.compounding.name,
        iterations=result.iterations,
        converged=result.converged,
        final_residual=str(result.final_residual),
        status=result.status.value,
    )


def calculate_analytics_endpoint(
    request: AnalyticsRequest,
    calendar_provider: CalendarProvider,
) -> AnalyticsResponse:
    """Calculate bond analytics by delegating to the core engine.

    Args:
        request: Validated analytics request.
        calendar_provider: Calendar provider for calendar resolution.

    Returns:
        AnalyticsResponse with all risk measures.

    Raises:
        CalendarNotFoundError: If the requested calendar is not registered.
        BondValidationError: If bond input validation fails.
        InvalidCurrencyError: If currency is not supported.
        ValueError: If validation fails (domain, finite checks).
        CalculationError: If analytics calculation fails.
    """
    # Resolve calendar
    calendar = calendar_provider.get(request.bond.calendar)

    # Convert bond input to core Bond model
    bond = _convert_bond_input(request.bond)

    # Determine ex_coupon_days (request-level overrides bond-level)
    ex_coupon_days = (
        request.ex_coupon_days if request.ex_coupon_days is not None else bond.ex_coupon_days
    )

    # Invoke core analytics engine
    result: AnalyticsResult = calculate_analytics(
        bond=bond,
        settlement_date=request.settlement_date,
        yield_rate=Decimal(request.yield_rate),
        compounding=request.compounding,
        calendar=calendar,
        ex_coupon_days=ex_coupon_days,
        demand_elasticity=(
            DemandElasticityParameters(
                reference_price=Decimal(request.demand_elasticity.reference_price),
                reference_quantity=Decimal(request.demand_elasticity.reference_quantity),
                elasticity=Decimal(request.demand_elasticity.elasticity),
            )
            if request.demand_elasticity is not None
            else None
        ),
    )

    # Build response
    sensitivity_response = _convert_sensitivity_result(result.price_sensitivity)

    elasticity_response = (
        ElasticityResponse(
            reference_price=str(result.demand_elasticity.reference_price),
            reference_quantity=str(result.demand_elasticity.reference_quantity),
            elasticity=str(result.demand_elasticity.elasticity),
            current_price=str(result.demand_elasticity.current_price),
            implied_quantity=str(result.demand_elasticity.implied_quantity),
            revenue_at_current=str(result.demand_elasticity.revenue_at_current),
        )
        if result.demand_elasticity is not None
        else None
    )

    return AnalyticsResponse(
        yield_to_maturity=str(result.yield_to_maturity),
        macaulay_duration=str(result.macaulay_duration),
        modified_duration=str(result.modified_duration),
        convexity=str(result.convexity),
        dv01=str(result.dv01),
        price_sensitivity=sensitivity_response,
        demand_elasticity=elasticity_response,
    )
