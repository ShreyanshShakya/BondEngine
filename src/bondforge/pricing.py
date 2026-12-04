"""Yield-based fixed-income cash-flow pricing and accrued interest.

Curve-based pricing and yield solving are intentionally separate milestones.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from .calendars import HolidayCalendar, adjust_business_day
from .currencies.registry import CurrencyPrecisionRegistry, round_monetary
from .day_count import year_fraction
from .enums import CompoundingFrequency, InstrumentType
from .exceptions import BondValidationError, CalculationError
from .instruments import Bond
from .schedule import CashFlow, CouponSchedule, generate_coupon_schedule


@dataclass(frozen=True, slots=True)
class PricingResult:
    """Auditable yield-based pricing result with currency-rounded outputs."""

    bond_id: str
    currency: str
    settlement_date: date
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    cash_flows: tuple[CashFlow, ...]
    unrounded_dirty_price: Decimal
    unrounded_accrued_interest: Decimal


def _date(value: date, name: str) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError(f"{name} must be datetime.date, not datetime")


def _decimal(value: Decimal | str | int, name: str) -> Decimal:
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError(f"{name} must be Decimal-compatible") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def _compounding(value: CompoundingFrequency | str) -> CompoundingFrequency:
    try:
        return value if isinstance(value, CompoundingFrequency) else CompoundingFrequency(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Unsupported compounding frequency: {value!r}") from exc


def _year_fraction_for_cashflow(
    schedule: CouponSchedule,
    start: date,
    end: date,
    period_index: int,
) -> Decimal:
    if schedule.day_count.value != "ACT_ACT_ICMA":
        return year_fraction(
            start,
            end,
            schedule.day_count,
            termination_date=schedule.maturity_date
            if schedule.day_count.value == "THIRTY_E_360_ISDA"
            else None,
        )

    # ICMA requires complete nominal coupon reference periods. Use the
    # schedule's complete reference-period grid, extending it when a
    # business-day-adjusted payment date falls beyond contractual maturity.
    refs = sorted({ref for period in schedule.contractual_periods for ref in period.reference_periods})
    if not refs:
        raise CalculationError("ACT/ACT ICMA schedule has no nominal reference periods")
    months = 12 // schedule.frequency
    from .schedule import _add_months  # internal date-grid primitive shared with schedule generation

    first_start = refs[0][0]
    while first_start > start:
        previous = _add_months(first_start, -months, False)
        refs.insert(0, (previous, first_start))
        first_start = previous
    last_end = refs[-1][1]
    while last_end < end:
        next_end = _add_months(last_end, months, False)
        refs.append((last_end, next_end))
        last_end = next_end
    return year_fraction(
        start,
        end,
        schedule.day_count,
        reference_periods=refs,
        frequency=schedule.frequency,
    )


def _discount_factor(
    yield_rate: float,
    time: float,
    compounding: CompoundingFrequency,
) -> float:
    if compounding is CompoundingFrequency.CONTINUOUS:
        exponent = -yield_rate * time
        if exponent > 709 or exponent < -745:
            raise CalculationError("continuous discount factor overflow/underflow")
        value = math.exp(exponent)
    else:
        periods = {
            CompoundingFrequency.ANNUAL: 1,
            CompoundingFrequency.SEMIANNUAL: 2,
            CompoundingFrequency.QUARTERLY: 4,
            CompoundingFrequency.MONTHLY: 12,
        }[compounding]
        base = 1.0 + yield_rate / periods
        if base <= 0:
            raise ValueError(f"yield must be greater than {-periods} for {compounding.value}")
        exponent = -periods * time
        value = base**exponent
    if not math.isfinite(value) or value <= 0:
        raise CalculationError("discount factor must be finite and strictly positive")
    return value


def _build_schedule(\n    bond: Bond, calendar: HolidayCalendar, ex_coupon_days: int\n) -> CouponSchedule:
    return generate_coupon_schedule(
        bond_id=bond.bond_id,
        issue_date=bond.issue_date,
        maturity_date=bond.maturity_date,
        frequency=bond.coupon_frequency.value,
        coupon_rate=bond.coupon_rate,
        face_value=bond.face_value,
        day_count=bond.day_count,
        calendar=calendar,
        business_day_convention=bond.business_day_convention,
        generation_mode=bond.generation_mode,
        end_of_month_rule=bond.end_of_month_rule,
        first_coupon_date=bond.first_coupon_date,
        last_coupon_date=bond.last_coupon_date,
        ex_coupon_days=ex_coupon_days,
        ex_coupon_convention=bond.ex_coupon_convention,
    )


def _accrued_interest(
    bond: Bond,
    schedule: CouponSchedule | None,
    settlement_date: date,
    calendar: HolidayCalendar,
    ex_coupon_days: int,
) -> Decimal:
    if bond.instrument_type is InstrumentType.ZERO_COUPON or settlement_date == bond.issue_date:
        return Decimal(0)
    assert schedule is not None

    active = next(
        (
            period
            for period in schedule.adjusted_periods
            if period.contractual_period.accrual_start_date <= settlement_date
            < period.contractual_period.accrual_end_date
        ),
        None,
    )
    if active is None:
        return Decimal(0)

    contractual = active.contractual_period
    full_fraction = contractual.year_fraction
    if full_fraction <= 0:
        raise CalculationError("coupon period year fraction must be positive")

    if active.ex_coupon_date is not None and settlement_date >= active.ex_coupon_date:
        remaining_fraction = _year_fraction_for_cashflow(
            schedule,
            settlement_date,
            active.adjusted_payment_date,
            contractual.period_index,
        )
        accrued = -active.coupon_amount * remaining_fraction / full_fraction
    else:
        accrued_fraction = year_fraction(
            contractual.accrual_start_date,
            settlement_date,
            bond.day_count,
            reference_periods=contractual.reference_periods or None,
            frequency=schedule.frequency if bond.day_count.value == "ACT_ACT_ICMA" else None,
            termination_date=bond.maturity_date if bond.day_count.value == "THIRTY_E_360_ISDA" else None,
        )
        accrued = active.coupon_amount * accrued_fraction / full_fraction
    return accrued


def price_bond(
    bond: Bond,
    settlement_date: date,
    yield_rate: Decimal | str | int,
    compounding: CompoundingFrequency | str,
    *,
    calendar: HolidayCalendar,
    ex_coupon_days: int | None = None,
    registry: CurrencyPrecisionRegistry | None = None,
) -> PricingResult:
    """Price a fixed-rate or zero-coupon bond from yield at a settlement date.

    Dirty price is the PV of buyer-eligible cash flows. Dirty price and
    accrued interest are rounded independently; clean price is derived from
    those rounded values to preserve P_dirty = P_clean + AI exactly.
    """
    if not isinstance(bond, Bond):
        raise TypeError("bond must be a Bond")
    _date(settlement_date, "settlement_date")
    if settlement_date < bond.issue_date or settlement_date > bond.maturity_date:
        raise BondValidationError("settlement_date must be between issue_date and maturity_date")
    if not isinstance(calendar, HolidayCalendar):
        raise TypeError("calendar must be a HolidayCalendar")

    y_decimal = _decimal(yield_rate, "yield_rate")
    selected_compounding = _compounding(compounding)
    if selected_compounding is not CompoundingFrequency.CONTINUOUS:
        m = {
            CompoundingFrequency.ANNUAL: 1,
            CompoundingFrequency.SEMIANNUAL: 2,
            CompoundingFrequency.QUARTERLY: 4,
            CompoundingFrequency.MONTHLY: 12,
        }[selected_compounding]
        if y_decimal <= Decimal(-m):
            raise ValueError(f"yield_rate must be greater than {-m} for {selected_compounding.value}")
    if ex_coupon_days is not None and (type(ex_coupon_days) is not int or not 0 <= ex_coupon_days <= 30):
        raise ValueError("ex_coupon_days must be an integer from 0 through 30")

    effective_ex_days = bond.ex_coupon_days if ex_coupon_days is None else ex_coupon_days
    schedule: CouponSchedule | None = None
    if bond.instrument_type is InstrumentType.FIXED_RATE:
        schedule = _build_schedule(bond, calendar, effective_ex_days)
        cash_flows = tuple(schedule.get_eligible_cashflows(settlement_date))
    else:
        payment_date = adjust_business_day(\n            bond.maturity_date, bond.business_day_convention, calendar\n        )
        cash_flows = (
            CashFlow(
                period=1,
                payment_date=payment_date,
                coupon_amount=Decimal(0),
                principal_amount=bond.face_value,
                total_amount=bond.face_value,
                year_fraction=Decimal(0),
            ),
        ) if payment_date >= settlement_date else ()

    y = float(y_decimal)
    pv = 0.0
    for cash_flow in cash_flows:
        if cash_flow.payment_date < settlement_date:
            continue
        t_decimal = _year_fraction_for_cashflow(
            schedule,
            settlement_date,
            cash_flow.payment_date,
            cash_flow.period - 1,
        ) if schedule is not None else year_fraction(
            settlement_date,
            cash_flow.payment_date,
            bond.day_count,
            termination_date=bond.maturity_date if bond.day_count.value == "THIRTY_E_360_ISDA" else None,
        )
        t = float(t_decimal)
        if t < 0:
            raise CalculationError("cash-flow time from settlement cannot be negative")
        df = _discount_factor(y, t, selected_compounding)
        pv += float(cash_flow.total_amount) * df

    if not math.isfinite(pv):
        raise CalculationError("dirty price calculation produced a non-finite result")
    unrounded_dirty = Decimal(str(pv))
    unrounded_ai = _accrued_interest(
        bond, schedule, settlement_date, calendar, effective_ex_days
    )

    active_registry = registry
    dirty_rounded = round_monetary(unrounded_dirty, bond.currency, active_registry)
    ai_rounded = round_monetary(unrounded_ai, bond.currency, active_registry)
    clean_rounded = dirty_rounded - ai_rounded
    return PricingResult(
        bond_id=bond.bond_id,
        currency=bond.currency,
        settlement_date=settlement_date,
        clean_price=clean_rounded,
        dirty_price=dirty_rounded,
        accrued_interest=ai_rounded,
        cash_flows=cash_flows,
        unrounded_dirty_price=unrounded_dirty,
        unrounded_accrued_interest=unrounded_ai,
    )
