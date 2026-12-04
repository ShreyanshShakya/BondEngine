"""Contractual coupon schedule generation and adjusted payment schedules."""

from __future__ import annotations

import calendar as month_calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from .calendars import HolidayCalendar, adjust_business_day
from .day_count import year_fraction
from .enums import (
    BusinessDayConvention,
    DayCountConvention,
    ExCouponConvention,
    GenerationMode,
)


@dataclass(frozen=True, slots=True)
class ContractualCouponPeriod:
    period_index: int
    accrual_start_date: date
    accrual_end_date: date
    unadjusted_payment_date: date
    coupon_rate: Decimal
    face_value: Decimal
    day_count: DayCountConvention
    is_stub: bool
    stub_type: str | None
    year_fraction: Decimal
    reference_periods: tuple[tuple[date, date], ...]


@dataclass(frozen=True, slots=True)
class CashFlow:
    period: int
    payment_date: date
    coupon_amount: Decimal
    principal_amount: Decimal
    total_amount: Decimal
    year_fraction: Decimal


@dataclass(frozen=True, slots=True)
class AdjustedPaymentPeriod:
    period_index: int
    contractual_period: ContractualCouponPeriod
    adjusted_payment_date: date
    ex_coupon_date: date | None
    coupon_amount: Decimal
    face_value: Decimal
    is_final: bool

    def to_cashflow(self, eligible: bool = True) -> CashFlow:
        coupon = self.coupon_amount if eligible else Decimal(0)
        principal = self.face_value if self.is_final else Decimal(0)
        return CashFlow(
            period=self.period_index,
            payment_date=self.adjusted_payment_date,
            coupon_amount=coupon,
            principal_amount=principal,
            total_amount=coupon + principal,
            year_fraction=self.contractual_period.year_fraction,
        )


@dataclass(frozen=True, slots=True)
class CouponSchedule:
    bond_id: str
    contractual_periods: tuple[ContractualCouponPeriod, ...]
    adjusted_periods: tuple[AdjustedPaymentPeriod, ...]
    issue_date: date
    maturity_date: date
    frequency: int
    day_count: DayCountConvention
    business_day_convention: BusinessDayConvention
    calendar: HolidayCalendar
    ex_coupon_days: int
    ex_coupon_convention: ExCouponConvention
    generation_mode: GenerationMode

    def get_eligible_cashflows(self, settlement_date: date) -> list[CashFlow]:
        _validate_date(settlement_date, "settlement_date")
        result: list[CashFlow] = []
        for period in self.adjusted_periods:
            if period.adjusted_payment_date < settlement_date:
                continue
            coupon_eligible = (
                period.ex_coupon_date is None or settlement_date < period.ex_coupon_date
            )
            result.append(period.to_cashflow(eligible=coupon_eligible))
        return result


def _validate_date(value: date, name: str) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError(f"{name} must be datetime.date, not datetime")


def _month_end(value: date) -> bool:
    return value.day == month_calendar.monthrange(value.year, value.month)[1]


def _add_months(value: date, months: int, end_of_month_rule: bool) -> date:
    absolute_month = value.year * 12 + value.month - 1 + months
    year, month_zero = divmod(absolute_month, 12)
    month = month_zero + 1
    last_day = month_calendar.monthrange(year, month)[1]
    day = last_day if end_of_month_rule and _month_end(value) else min(value.day, last_day)
    return date(year, month, day)


def _regular_dates(
    issue_date: date,
    maturity_date: date,
    months: int,
    mode: GenerationMode,
    end_of_month_rule: bool,
) -> list[date]:
    if mode is GenerationMode.FORWARD:
        dates = [issue_date]
        step = 1
        while True:
            next_date = _add_months(issue_date, step * months, end_of_month_rule)
            if next_date >= maturity_date:
                break
            if next_date <= dates[-1]:
                raise ValueError("coupon date generation did not advance")
            dates.append(next_date)
            step += 1
        dates.append(maturity_date)
        return dates

    descending = [maturity_date]
    step = 1
    while True:
        previous = _add_months(maturity_date, -step * months, end_of_month_rule)
        if previous <= issue_date:
            break
        if previous >= descending[-1]:
            raise ValueError("coupon date generation did not move backwards")
        descending.append(previous)
        step += 1
    descending.append(issue_date)
    return list(reversed(descending))


def _reference_periods(
    start: date,
    end: date,
    index: int,
    count: int,
    months: int,
    end_of_month_rule: bool,
) -> tuple[tuple[date, date], ...]:
    if index == 0:
        refs: list[tuple[date, date]] = []
        step = 1
        while True:
            ref_start = _add_months(end, -step * months, end_of_month_rule)
            ref_end = _add_months(end, -(step - 1) * months, end_of_month_rule)
            refs.append((ref_start, ref_end))
            if ref_start <= start:
                return tuple(reversed(refs))
            step += 1

    if index == count - 1:
        refs = []
        step = 1
        while True:
            ref_start = _add_months(start, (step - 1) * months, end_of_month_rule)
            ref_end = _add_months(start, step * months, end_of_month_rule)
            refs.append((ref_start, ref_end))
            if ref_end >= end:
                return tuple(refs)
            step += 1

    return ((start, end),)


def _is_grid_date(value: date, anchor: date, months: int, end_of_month_rule: bool) -> bool:
    month_offset = (value.year - anchor.year) * 12 + value.month - anchor.month
    if month_offset % months:
        return False
    return _add_months(anchor, month_offset, end_of_month_rule) == value


def _classify_stub(
    start: date,
    end: date,
    months: int,
    *,
    first: bool,
    last: bool,
    grid_anchor: date,
    end_of_month_rule: bool,
) -> str | None:
    if _is_grid_date(start, grid_anchor, months, end_of_month_rule) and _is_grid_date(
        end, grid_anchor, months, end_of_month_rule
    ):
        return None

    actual_days = (end - start).days
    if first and not _is_grid_date(start, grid_anchor, months, end_of_month_rule):
        previous_nominal = _add_months(end, -months, end_of_month_rule)
        regular_days = (end - previous_nominal).days
        return "SHORT_FIRST" if actual_days < regular_days else "LONG_FIRST"
    if last and not _is_grid_date(end, grid_anchor, months, end_of_month_rule):
        next_nominal = _add_months(start, months, end_of_month_rule)
        regular_days = (next_nominal - start).days
        return "SHORT_LAST" if actual_days < regular_days else "LONG_LAST"
    raise ValueError("only the first or final coupon period may be irregular")


def _ex_coupon_date(
    payment_date: date,
    days: int,
    convention: ExCouponConvention,
    calendar: HolidayCalendar,
) -> date | None:
    if days == 0:
        return None
    if convention is ExCouponConvention.CALENDAR_DAYS:
        return payment_date - timedelta(days=days)
    if convention is ExCouponConvention.BUSINESS_DAYS:
        return calendar.subtract_business_days(payment_date, days)
    raise ValueError("MARKET_SPECIFIC ex-coupon dates require a market-specific provider")


def generate_coupon_schedule(
    *,
    bond_id: str,
    issue_date: date,
    maturity_date: date,
    frequency: int,
    coupon_rate: Decimal | str,
    face_value: Decimal | str,
    day_count: DayCountConvention | str,
    calendar: HolidayCalendar,
    business_day_convention: BusinessDayConvention | str = BusinessDayConvention.MODIFIED_FOLLOWING,
    generation_mode: GenerationMode | str = GenerationMode.BACKWARD,
    end_of_month_rule: bool = False,
    first_coupon_date: date | None = None,
    last_coupon_date: date | None = None,
    ex_coupon_days: int = 0,
    ex_coupon_convention: ExCouponConvention | str = ExCouponConvention.CALENDAR_DAYS,
) -> CouponSchedule:
    """Generate contractual periods first, then a separate adjusted payment schedule."""
    _validate_date(issue_date, "issue_date")
    _validate_date(maturity_date, "maturity_date")
    if issue_date >= maturity_date:
        raise ValueError("maturity_date must be after issue_date")
    if type(frequency) is not int or frequency not in {1, 2, 4, 12}:
        raise ValueError("frequency must be one of 1, 2, 4, or 12")
    if not isinstance(calendar, HolidayCalendar):
        raise TypeError("calendar must be a HolidayCalendar")
    if type(ex_coupon_days) is not int or ex_coupon_days < 0:
        raise ValueError("ex_coupon_days must be a non-negative integer")

    rate = Decimal(str(coupon_rate))
    face = Decimal(str(face_value))
    if not rate.is_finite() or rate <= 0:
        raise ValueError("coupon_rate must be finite and positive")
    if not face.is_finite() or face <= 0:
        raise ValueError("face_value must be finite and positive")

    selected_day_count = (
        day_count if isinstance(day_count, DayCountConvention) else DayCountConvention(day_count)
    )
    selected_bdc = (
        business_day_convention
        if isinstance(business_day_convention, BusinessDayConvention)
        else BusinessDayConvention(business_day_convention)
    )
    selected_mode = (
        generation_mode
        if isinstance(generation_mode, GenerationMode)
        else GenerationMode(generation_mode)
    )
    selected_ex = (
        ex_coupon_convention
        if isinstance(ex_coupon_convention, ExCouponConvention)
        else ExCouponConvention(ex_coupon_convention)
    )

    for name, coupon_date in (
        ("first_coupon_date", first_coupon_date),
        ("last_coupon_date", last_coupon_date),
    ):
        if coupon_date is not None:
            _validate_date(coupon_date, name)
            if coupon_date <= issue_date or coupon_date > maturity_date:
                raise ValueError(f"{name} must be after issue_date and on or before maturity_date")
    if first_coupon_date is not None and first_coupon_date >= maturity_date:
        raise ValueError("first_coupon_date must be before maturity_date")
    if last_coupon_date is not None and last_coupon_date <= issue_date:
        raise ValueError("last_coupon_date must be after issue_date")
    if (
        first_coupon_date is not None
        and last_coupon_date is not None
        and first_coupon_date >= last_coupon_date
    ):
        raise ValueError("first_coupon_date must be before last_coupon_date")

    months = 12 // frequency
    if first_coupon_date is not None:
        # Explicit first coupon anchors the regular grid that follows it.
        boundaries = [issue_date, first_coupon_date]
        final_anchor = last_coupon_date or maturity_date
        step = 1
        while True:
            nxt = _add_months(first_coupon_date, step * months, end_of_month_rule)
            if nxt >= final_anchor:
                break
            boundaries.append(nxt)
            step += 1
        if last_coupon_date is not None:
            if not _is_grid_date(last_coupon_date, first_coupon_date, months, end_of_month_rule):
                raise ValueError(
                    "first_coupon_date and last_coupon_date must align to coupon frequency"
                )
            boundaries.append(last_coupon_date)
        boundaries.append(maturity_date)
    elif last_coupon_date is not None:
        # Explicit last coupon anchors the regular grid preceding it.
        descending = [maturity_date, last_coupon_date]
        step = 1
        while True:
            previous = _add_months(last_coupon_date, -step * months, end_of_month_rule)
            if previous <= issue_date:
                break
            descending.append(previous)
            step += 1
        descending.append(issue_date)
        boundaries = list(reversed(descending))
    else:
        boundaries = _regular_dates(
            issue_date, maturity_date, months, selected_mode, end_of_month_rule
        )
    # Explicit dates override the generated boundary grid without changing
    # contractual accrual dates or silently duplicating coupon dates.
    for explicit_date in (first_coupon_date, last_coupon_date):
        if explicit_date is not None and explicit_date not in boundaries:
            boundaries.append(explicit_date)
    boundaries = sorted(set(boundaries))
    if boundaries[0] != issue_date or boundaries[-1] != maturity_date:
        raise ValueError("generated schedule must begin at issue_date and end at maturity_date")
    if any(left >= right for left, right in zip(boundaries, boundaries[1:], strict=False)):
        raise ValueError("coupon dates must be strictly increasing")

    raw_periods: list[tuple[date, date]] = list(zip(boundaries, boundaries[1:], strict=False))
    contractual: list[ContractualCouponPeriod] = []
    for index, (start, end) in enumerate(raw_periods):
        first = index == 0
        last = index == len(raw_periods) - 1
        grid_anchor = (
            maturity_date
            if len(raw_periods) == 1
            else first_coupon_date
            or last_coupon_date
            or (maturity_date if selected_mode is GenerationMode.BACKWARD else issue_date)
        )
        stub_type = _classify_stub(
            start,
            end,
            months,
            first=first,
            last=last,
            grid_anchor=grid_anchor,
            end_of_month_rule=end_of_month_rule,
        )
        refs: tuple[tuple[date, date], ...] = ()
        if selected_day_count is DayCountConvention.ACT_ACT_ICMA:
            refs = (
                ((start, end),)
                if stub_type is None
                else _reference_periods(
                    start, end, index, len(raw_periods), months, end_of_month_rule
                )
            )
        fraction = year_fraction(
            start,
            end,
            selected_day_count,
            reference_periods=refs or None,
            frequency=frequency if refs else None,
            termination_date=maturity_date
            if selected_day_count is DayCountConvention.THIRTY_E_360_ISDA
            else None,
        )
        contractual.append(
            ContractualCouponPeriod(
                period_index=index + 1,
                accrual_start_date=start,
                accrual_end_date=end,
                unadjusted_payment_date=end,
                coupon_rate=rate,
                face_value=face,
                day_count=selected_day_count,
                is_stub=stub_type is not None,
                stub_type=stub_type,
                year_fraction=fraction,
                reference_periods=refs,
            )
        )

    adjusted: list[AdjustedPaymentPeriod] = []
    for index, period in enumerate(contractual):
        payment = adjust_business_day(period.unadjusted_payment_date, selected_bdc, calendar)
        ex_date = _ex_coupon_date(payment, ex_coupon_days, selected_ex, calendar)
        coupon = face * rate * period.year_fraction
        adjusted.append(
            AdjustedPaymentPeriod(
                period_index=period.period_index,
                contractual_period=period,
                adjusted_payment_date=payment,
                ex_coupon_date=ex_date,
                coupon_amount=coupon,
                face_value=face,
                is_final=index == len(contractual) - 1,
            )
        )

    return CouponSchedule(
        bond_id=bond_id,
        contractual_periods=tuple(contractual),
        adjusted_periods=tuple(adjusted),
        issue_date=issue_date,
        maturity_date=maturity_date,
        frequency=frequency,
        day_count=selected_day_count,
        business_day_convention=selected_bdc,
        calendar=calendar,
        ex_coupon_days=ex_coupon_days,
        ex_coupon_convention=selected_ex,
        generation_mode=selected_mode,
    )
