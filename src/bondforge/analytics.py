"""Yield solving and fixed-income risk analytics.

All calculations reuse the pricing engine's buyer-eligible cash flows, day-count
fractions, ex-coupon treatment, and compounding implementation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from scipy.optimize import brentq

from .calendars import HolidayCalendar
from .demand import (
    DemandElasticityParameters,
    ElasticityResult,
    calculate_demand_elasticity,
)
from .enums import COMPOUNDING_PERIODS, CompoundingFrequency, InstrumentType, SolverStatus
from .exceptions import BondValidationError, CalculationError
from .instruments import Bond
from .pricing import (
    _build_schedule,
    _discount_factor,
    _selected_compounding,
    _validate_date,
    _year_fraction_for_cashflow,
    _zero_coupon_time,
    price_bond,
)
from .schedule import CashFlow

PRICE_ABSOLUTE_TOLERANCE = 1e-8
PRICE_RELATIVE_TOLERANCE = 1e-10
MAX_BRACKET_EXPANSIONS = 20


@dataclass(frozen=True, slots=True)
class YieldResult:
    """Yield solver estimate and explicit terminal status."""

    yield_rate: Decimal
    compounding: CompoundingFrequency
    iterations: int
    converged: bool
    final_residual: float
    status: SolverStatus


@dataclass(frozen=True, slots=True)
class SensitivityResult:
    """Repriced price levels and changes for named yield-shock scenarios."""

    base_price: Decimal
    shocked_prices: dict[str, Decimal]
    price_changes: dict[str, Decimal]
    dv01: Decimal
    convexity_adjustment: Decimal


@dataclass(frozen=True, slots=True)
class AnalyticsResult:
    """Yield and first-/second-order risk measures for a bond."""

    yield_to_maturity: Decimal
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: Decimal
    price_sensitivity: SensitivityResult
    demand_elasticity: ElasticityResult | None = None


def _cashflows_and_times(
    bond: Bond,
    settlement_date: date,
    calendar: HolidayCalendar,
    ex_coupon_days: int | None,
) -> tuple[tuple[CashFlow, ...], tuple[float, ...]]:
    if not isinstance(bond, Bond):
        raise TypeError("bond must be a Bond")
    _validate_date(settlement_date, "settlement_date")
    if settlement_date < bond.issue_date or settlement_date >= bond.maturity_date:
        raise BondValidationError("settlement_date must be between issue_date and maturity_date")
    if not isinstance(calendar, HolidayCalendar):
        raise TypeError("calendar must be a HolidayCalendar")
    if calendar.code != bond.calendar:
        raise BondValidationError(
            "calendar code "
            f"{calendar.code.value} does not match bond calendar {bond.calendar.value}"
        )
    effective_ex_days = bond.ex_coupon_days if ex_coupon_days is None else ex_coupon_days
    if type(effective_ex_days) is not int or not 0 <= effective_ex_days <= 30:
        raise ValueError("ex_coupon_days must be an integer from 0 through 30")
    schedule = (
        _build_schedule(bond, calendar, effective_ex_days)
        if bond.instrument_type is InstrumentType.FIXED_RATE
        else None
    )
    if schedule is not None:
        flows = tuple(schedule.get_eligible_cashflows(settlement_date))
        times = tuple(
            float(_year_fraction_for_cashflow(schedule, settlement_date, flow.payment_date))
            for flow in flows
        )
    else:
        from .calendars import adjust_business_day

        payment_date = adjust_business_day(
            bond.maturity_date, bond.business_day_convention, calendar
        )
        flows = (
            CashFlow(
                period=1,
                payment_date=payment_date,
                coupon_amount=Decimal(0),
                principal_amount=bond.face_value,
                total_amount=bond.face_value,
                year_fraction=Decimal(0),
            ),
        )
        times = (float(_zero_coupon_time(bond, settlement_date, payment_date)),)
    if not flows or any(flow.total_amount < 0 for flow in flows):
        raise CalculationError("analytics require at least one non-negative eligible cash flow")
    if any(not math.isfinite(t) or t < 0 for t in times):
        raise CalculationError("cash-flow times must be finite and non-negative")
    return flows, times


def _periods(compounding: CompoundingFrequency) -> int | None:
    return COMPOUNDING_PERIODS[compounding]


def _price_and_derivative(
    flows: tuple[CashFlow, ...],
    times: tuple[float, ...],
    yield_rate: float,
    compounding: CompoundingFrequency,
) -> tuple[float, float, float, float]:
    pv = 0.0
    weighted_time = 0.0
    weighted_convexity = 0.0
    for flow, time in zip(flows, times, strict=True):
        discount = _discount_factor(yield_rate, time, compounding)
        present_value = float(flow.total_amount) * discount
        pv += present_value
        weighted_time += time * present_value
        m = _periods(compounding)
        if m is None:
            weighted_convexity += time * time * present_value
        else:
            weighted_convexity += time * (time + 1.0 / m) * present_value
    if not math.isfinite(pv) or pv <= 0:
        raise CalculationError("yield valuation produced a non-positive or non-finite price")
    macaulay = weighted_time / pv
    m = _periods(compounding)
    if m is None:
        modified = macaulay
        convexity = weighted_convexity / pv
        derivative = -macaulay * pv
    else:
        base = 1.0 + yield_rate / m
        if base <= 0:
            raise ValueError(f"yield must be greater than {-m} for {compounding.value}")
        modified = macaulay / base
        convexity = weighted_convexity / (pv * base * base)
        derivative = -modified * pv
    if not all(math.isfinite(value) for value in (derivative, macaulay, modified, convexity)):
        raise CalculationError("yield risk analytics produced a non-finite result")
    return pv, derivative, macaulay, convexity


def _operational_bounds(compounding: CompoundingFrequency) -> tuple[float, float]:
    m = _periods(compounding)
    return (-10.0, 10.0) if m is None else (-float(m) + 1e-10, 10.0)


def solve_yield(
    bond: Bond,
    settlement_date: date,
    market_dirty_price: Decimal | str | int,
    compounding: CompoundingFrequency | str,
    *,
    calendar: HolidayCalendar,
    initial_guess: float | None = None,
    abs_tol: float = 1e-10,
    rel_tol: float = 1e-12,
    max_iter: int = 100,
    ex_coupon_days: int | None = None,
) -> YieldResult:
    """Solve dirty-price YTM with bounded safeguarded Newton and Brent fallback."""
    selected = _selected_compounding(compounding)
    try:
        market = Decimal(str(market_dirty_price))
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError("market_dirty_price must be Decimal-compatible") from exc
    if not market.is_finite() or market <= 0:
        raise ValueError("market_dirty_price must be finite and strictly positive")
    if not math.isfinite(abs_tol) or not 0 < abs_tol <= 1e-6:
        raise ValueError("abs_tol must be finite and in (0, 1e-6]")
    if not math.isfinite(rel_tol) or not 0 < rel_tol <= 1e-8:
        raise ValueError("rel_tol must be finite and in (0, 1e-8]")
    if type(max_iter) is not int or not 10 <= max_iter <= 1000:
        raise ValueError("max_iter must be an integer from 10 through 1000")

    flows, times = _cashflows_and_times(bond, settlement_date, calendar, ex_coupon_days)
    lower, upper = _operational_bounds(selected)
    if initial_guess is not None:
        if not math.isfinite(initial_guess) or not lower <= initial_guess <= upper:
            raise ValueError(
                "initial_guess must be finite and inside the operational search interval"
            )
        center = float(initial_guess)
    else:
        years = max((bond.maturity_date - settlement_date).days / 365.0, 1e-12)
        face = float(bond.face_value)
        price = float(market)
        if bond.instrument_type is InstrumentType.ZERO_COUPON:
            try:
                center = (face / price) ** (1.0 / years) - 1.0
            except (OverflowError, ZeroDivisionError):
                center = 0.0
        else:
            coupon = float(bond.face_value * bond.coupon_rate)
            center = (coupon + (face - price) / years) / ((face + price) / 2.0)
        if not math.isfinite(center):
            center = 0.0
        center = min(max(center, lower), upper)

    target = float(market)
    best_y = center
    best_residual = math.inf

    def objective(y: float) -> float:
        nonlocal best_y, best_residual
        price, _, _, _ = _price_and_derivative(flows, times, y, selected)
        residual = price - target
        if abs(residual) < best_residual:
            best_y, best_residual = y, abs(residual)
        return residual

    try:
        f_center = objective(center)
        if f_center == 0.0:
            return YieldResult(Decimal(str(center)), selected, 0, True, 0.0, SolverStatus.CONVERGED)
        radius = max(0.01, 0.10 * abs(center))
        bracket: tuple[float, float] | None = None
        for _ in range(MAX_BRACKET_EXPANSIONS):
            lo, hi = max(lower, center - radius), min(upper, center + radius)
            if not lo < hi:
                break
            f_lo, f_hi = objective(lo), objective(hi)
            if f_lo == 0.0:
                return YieldResult(Decimal(str(lo)), selected, 0, True, 0.0, SolverStatus.CONVERGED)
            if f_hi == 0.0:
                return YieldResult(Decimal(str(hi)), selected, 0, True, 0.0, SolverStatus.CONVERGED)
            if (f_lo < 0 < f_hi) or (f_hi < 0 < f_lo):
                bracket = (lo, hi)
                break
            if lo == lower and hi == upper:
                break
            radius *= 2.0
        if bracket is None:
            return YieldResult(
                Decimal(str(best_y)), selected, 0, False, best_residual, SolverStatus.BRACKET_FAILED
            )

        lo, hi = bracket
        f_lo = objective(lo)
        candidate = center if lo < center < hi else (lo + hi) / 2.0
        f_candidate = objective(candidate)
        newton_budget = min(20, max_iter // 2)
        iterations = 0
        converged = False
        while iterations < newton_budget:
            price, derivative, _, _ = _price_and_derivative(flows, times, candidate, selected)
            price_tol = max(PRICE_ABSOLUTE_TOLERANCE, PRICE_RELATIVE_TOLERANCE * target)
            yield_tol = abs_tol + rel_tol * abs(candidate)
            if abs(f_candidate) <= price_tol and (hi - lo) / 2.0 <= yield_tol:
                converged = True
                break
            if not math.isfinite(derivative) or abs(derivative) < 1e-14:
                break
            proposal = candidate - f_candidate / derivative
            if (
                not math.isfinite(proposal)
                or not lo < proposal < hi
                or not lower < proposal < upper
            ):
                break
            f_proposal = objective(proposal)
            if abs(f_proposal) >= abs(f_candidate):
                break
            iterations += 1
            if f_lo * f_proposal <= 0:
                hi = proposal
            else:
                lo, f_lo = proposal, f_proposal
            candidate, f_candidate = proposal, f_proposal
            if f_candidate == 0.0:
                converged = True
                break
        if converged:
            return YieldResult(
                Decimal(str(candidate)),
                selected,
                iterations,
                True,
                abs(f_candidate),
                SolverStatus.CONVERGED,
            )
        remaining = max_iter - iterations
        if remaining > 0:
            root, result = brentq(
                objective,
                lo,
                hi,
                xtol=max(abs_tol, 5e-15),
                rtol=max(rel_tol, 4.0 * math.ulp(1.0)),
                maxiter=remaining,
                full_output=True,
                disp=False,
            )
            iterations += result.iterations
            residual = abs(objective(root))
            if result.converged and residual <= max(
                PRICE_ABSOLUTE_TOLERANCE, PRICE_RELATIVE_TOLERANCE * target
            ):
                return YieldResult(
                    Decimal(str(root)), selected, iterations, True, residual, SolverStatus.CONVERGED
                )
        return YieldResult(
            Decimal(str(best_y)), selected, iterations, False, best_residual, SolverStatus.MAX_ITER
        )
    except (CalculationError, OverflowError, ValueError, ZeroDivisionError):
        return YieldResult(
            Decimal(str(best_y)), selected, 0, False, best_residual, SolverStatus.DOMAIN_ERROR
        )


def calculate_analytics(
    bond: Bond,
    settlement_date: date,
    yield_rate: Decimal | str | int,
    compounding: CompoundingFrequency | str,
    *,
    calendar: HolidayCalendar,
    ex_coupon_days: int | None = None,
    demand_elasticity: DemandElasticityParameters | None = None,
) -> AnalyticsResult:
    """Calculate risk measures and optional caller-parameterized demand analytics."""
    selected = _selected_compounding(compounding)
    try:
        y_decimal = Decimal(str(yield_rate))
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError("yield_rate must be Decimal-compatible") from exc
    if not y_decimal.is_finite():
        raise ValueError("yield_rate must be finite")
    y = float(y_decimal)
    flows, times = _cashflows_and_times(bond, settlement_date, calendar, ex_coupon_days)
    base, _, macaulay, convexity = _price_and_derivative(flows, times, y, selected)
    m = _periods(selected)
    modified = macaulay if m is None else macaulay / (1.0 + y / m)
    dv01_value = -modified * base * 0.0001

    def shocked_price(short_shift: float, long_shift: float) -> float:
        max_time = max(times)
        total = 0.0
        for flow, time in zip(flows, times, strict=True):
            weight = 0.0 if max_time <= 0 else min(max(time / max_time, 0.0), 1.0)
            shift = short_shift + (long_shift - short_shift) * weight
            total += float(flow.total_amount) * _discount_factor(y + shift, time, selected)
        if not math.isfinite(total):
            raise CalculationError("shocked price is non-finite")
        return total

    scenarios = {
        "PARALLEL_UP_100BP": (0.01, 0.01),
        "PARALLEL_DOWN_100BP": (-0.01, -0.01),
        "STEEPENING": (-0.005, 0.005),
        "FLATTENING": (0.005, -0.005),
    }
    shocked = {name: Decimal(str(shocked_price(*shift))) for name, shift in scenarios.items()}
    changes = {name: value - Decimal(str(base)) for name, value in shocked.items()}
    sensitivity = SensitivityResult(
        base_price=Decimal(str(base)),
        shocked_prices=shocked,
        price_changes=changes,
        dv01=Decimal(str(dv01_value)),
        convexity_adjustment=Decimal(str(0.5 * convexity * base * 0.0001**2)),
    )
    elasticity_result = None
    if demand_elasticity is not None:
        clean_price = price_bond(
            bond,
            settlement_date,
            y_decimal,
            selected,
            calendar=calendar,
            ex_coupon_days=ex_coupon_days,
        ).clean_price
        elasticity_result = calculate_demand_elasticity(clean_price, demand_elasticity)

    return AnalyticsResult(
        yield_to_maturity=y_decimal,
        macaulay_duration=macaulay,
        modified_duration=modified,
        convexity=convexity,
        dv01=Decimal(str(dv01_value)),
        price_sensitivity=sensitivity,
        demand_elasticity=elasticity_result,
    )
