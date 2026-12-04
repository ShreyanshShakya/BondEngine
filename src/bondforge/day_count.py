"""Production day-count convention calculations.

All accrual intervals are half-open: [start, end). This module returns
Decimal year fractions; downstream pricing code controls rounding policy.
"""

from __future__ import annotations

import calendar
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal

from .enums import DayCountConvention

_SUPPORTED_ICMA_FREQUENCIES = frozenset({1, 2, 4, 12})


def _validate_date(value: date, *, name: str) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime.date, not a datetime")


def _validate_interval(start: date, end: date) -> None:
    _validate_date(start, name="start")
    _validate_date(end, name="end")
    if start > end:
        raise ValueError("start must be less than or equal to end")


def _fraction(numerator: int, denominator: int) -> Decimal:
    return Decimal(numerator) / Decimal(denominator)


def _is_last_day_of_february(value: date) -> bool:
    return value.month == 2 and value.day == calendar.monthrange(value.year, 2)[1]


def year_fraction_act_act_isda(start: date, end: date) -> Decimal:
    """Actual/Actual ISDA using calendar-year segments and half-open dates."""
    _validate_interval(start, end)
    if start == end:
        return Decimal(0)

    total = Decimal(0)
    current = start
    while current < end:
        next_year = date(current.year + 1, 1, 1) if current.year < 9999 else end
        segment_end = min(end, next_year)
        denominator = 366 if calendar.isleap(current.year) else 365
        total += _fraction((segment_end - current).days, denominator)
        current = segment_end
    return total


def year_fraction_act_act_icma(
    accrual_start: date,
    accrual_end: date,
    reference_periods: Sequence[tuple[date, date]],
    frequency: int,
) -> Decimal:
    """Actual/Actual ICMA over complete nominal reference periods."""
    _validate_interval(accrual_start, accrual_end)
    if accrual_start == accrual_end:
        return Decimal(0)
    if type(frequency) is not int or frequency not in _SUPPORTED_ICMA_FREQUENCIES:
        raise ValueError("frequency must be one of 1, 2, 4, or 12")
    if not isinstance(reference_periods, Sequence) or isinstance(reference_periods, (str, bytes)):
        raise TypeError("reference_periods must be a sequence of (start, end) date pairs")
    if not reference_periods:
        raise ValueError("ACT/ACT ICMA requires nominal reference periods")

    normalized: list[tuple[date, date]] = []
    previous_start: date | None = None
    previous_end: date | None = None
    for index, period in enumerate(reference_periods):
        if not isinstance(period, (tuple, list)) or len(period) != 2:
            raise ValueError(f"reference_periods[{index}] must contain exactly two dates")
        ref_start, ref_end = period
        _validate_date(ref_start, name=f"reference_periods[{index}].start")
        _validate_date(ref_end, name=f"reference_periods[{index}].end")
        if ref_start >= ref_end:
            raise ValueError(f"reference_periods[{index}] must have start before end")
        if previous_start is not None and ref_start < previous_start:
            raise ValueError("reference periods must be ordered")
        if previous_end is not None and ref_start < previous_end:
            raise ValueError("reference periods must not overlap")
        normalized.append((ref_start, ref_end))
        previous_start, previous_end = ref_start, ref_end

    covered_until = accrual_start
    total = Decimal(0)
    for ref_start, ref_end in normalized:
        segment_start = max(accrual_start, ref_start)
        segment_end = min(accrual_end, ref_end)
        if segment_start >= segment_end:
            continue
        if segment_start != covered_until:
            raise ValueError("reference periods do not contiguously cover accrual interval")
        segment_days = (segment_end - segment_start).days
        reference_days = (ref_end - ref_start).days
        total += _fraction(segment_days, reference_days * frequency)
        covered_until = segment_end
        if covered_until == accrual_end:
            break

    if covered_until != accrual_end:
        raise ValueError("reference periods do not cover accrual end")
    return total


def year_fraction_act_360(start: date, end: date) -> Decimal:
    """Actual/360 on a half-open accrual interval."""
    _validate_interval(start, end)
    return _fraction((end - start).days, 360)


def year_fraction_act_365_fixed(start: date, end: date) -> Decimal:
    """Actual/365 Fixed on a half-open accrual interval."""
    _validate_interval(start, end)
    return _fraction((end - start).days, 365)


def year_fraction_30_360_us(start: date, end: date) -> Decimal:
    """30/360 US using the QuantLib USA adjustment sequence, not NASD."""
    _validate_interval(start, end)
    if start == end:
        return Decimal(0)

    d1 = min(start.day, 30)
    d2 = end.day
    if _is_last_day_of_february(start):
        d1 = 30
    if d2 == 31 and d1 == 30:
        d2 = 30
    if _is_last_day_of_february(end) and _is_last_day_of_february(start):
        d2 = 30

    numerator = (
        (end.year - start.year) * 360
        + (end.month - start.month) * 30
        + (d2 - d1)
    )
    return _fraction(numerator, 360)


def year_fraction_30e_360(start: date, end: date) -> Decimal:
    """30E/360 (European): independently cap both day numbers at 30."""
    _validate_interval(start, end)
    if start == end:
        return Decimal(0)

    d1 = min(start.day, 30)
    d2 = min(end.day, 30)
    numerator = (
        (end.year - start.year) * 360
        + (end.month - start.month) * 30
        + (d2 - d1)
    )
    return _fraction(numerator, 360)


def year_fraction_30e_360_isda(
    start: date,
    end: date,
    *,
    termination_date: date,
) -> Decimal:
    """30E/360 ISDA (ISDA 2006 section 4.16(h)).

    termination_date is the contractual bond maturity date. The February
    month-end exception applies only when end itself equals that date.
    Day-31 adjustments always apply, including on the Termination Date.
    """
    _validate_interval(start, end)
    _validate_date(termination_date, name="termination_date")
    if termination_date < end:
        raise ValueError("termination_date must be on or after accrual end")
    if start == end:
        return Decimal(0)

    d1 = start.day
    d2 = end.day
    if _is_last_day_of_february(start) or d1 == 31:
        d1 = 30
    if d2 == 31:
        d2 = 30
    elif _is_last_day_of_february(end) and end != termination_date:
        d2 = 30

    numerator = (
        (end.year - start.year) * 360
        + (end.month - start.month) * 30
        + (d2 - d1)
    )
    return _fraction(numerator, 360)


def year_fraction(
    start: date,
    end: date,
    convention: DayCountConvention | str,
    *,
    reference_periods: Sequence[tuple[date, date]] | None = None,
    frequency: int | None = None,
    termination_date: date | None = None,
) -> Decimal:
    """Calculate a year fraction using one of BondForge seven conventions.

    ACT/ACT ICMA requires reference_periods and frequency. 30E/360 ISDA
    requires the contractual termination_date (bond maturity).
    """
    try:
        selected = (
            convention
            if isinstance(convention, DayCountConvention)
            else DayCountConvention(convention)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Unsupported day-count convention: {convention!r}") from exc

    if selected is DayCountConvention.ACT_ACT_ISDA:
        return year_fraction_act_act_isda(start, end)
    if selected is DayCountConvention.ACT_ACT_ICMA:
        if reference_periods is None or frequency is None:
            raise ValueError("ACT/ACT ICMA requires reference_periods and frequency")
        return year_fraction_act_act_icma(start, end, reference_periods, frequency)
    if selected is DayCountConvention.ACT_360:
        return year_fraction_act_360(start, end)
    if selected is DayCountConvention.ACT_365_FIXED:
        return year_fraction_act_365_fixed(start, end)
    if selected is DayCountConvention.THIRTY_360_US:
        return year_fraction_30_360_us(start, end)
    if selected is DayCountConvention.THIRTY_E_360:
        return year_fraction_30e_360(start, end)
    if selected is DayCountConvention.THIRTY_E_360_ISDA:
        if termination_date is None:
            raise ValueError("30E/360 ISDA requires the contractual termination_date")
        return year_fraction_30e_360_isda(start, end, termination_date=termination_date)
    raise ValueError(f"Unsupported day-count convention: {convention!r}")

