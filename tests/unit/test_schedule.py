# ruff: noqa: I001
from datetime import date
from decimal import Decimal

import pytest

from bondforge.calendars import standard_calendar
from bondforge.enums import (
    BusinessDayConvention,
    DayCountConvention,
    ExCouponConvention,
    GenerationMode,
)
from bondforge.schedule import generate_coupon_schedule


CALENDAR = standard_calendar("CUSTOM")
RATE = Decimal("0.06")
FACE = Decimal("1000")


def build(**overrides):
    args = {
        "bond_id": "TEST",
        "issue_date": date(2025, 1, 15),
        "maturity_date": date(2027, 1, 15),
        "frequency": 2,
        "coupon_rate": RATE,
        "face_value": FACE,
        "day_count": DayCountConvention.ACT_360,
        "calendar": CALENDAR,
    }
    args.update(overrides)
    return generate_coupon_schedule(**args)


def test_backward_regular_schedule_dates() -> None:
    schedule = build()
    assert [(p.accrual_start_date, p.accrual_end_date) for p in schedule.contractual_periods] == [
        (date(2025, 1, 15), date(2025, 7, 15)),
        (date(2025, 7, 15), date(2026, 1, 15)),
        (date(2026, 1, 15), date(2026, 7, 15)),
        (date(2026, 7, 15), date(2027, 1, 15)),
    ]


def test_forward_regular_schedule_dates() -> None:
    schedule = build(generation_mode=GenerationMode.FORWARD)
    assert [p.accrual_end_date for p in schedule.contractual_periods] == [
        date(2025, 7, 15),
        date(2026, 1, 15),
        date(2026, 7, 15),
        date(2027, 1, 15),
    ]


def test_short_first_stub_and_full_icma_reference_period() -> None:
    schedule = build(
        issue_date=date(2025, 1, 15),
        maturity_date=date(2027, 4, 15),
        first_coupon_date=date(2025, 4, 15),
        generation_mode=GenerationMode.FORWARD,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    first = schedule.contractual_periods[0]
    assert first.stub_type == "SHORT_FIRST"
    assert first.reference_periods == ((date(2024, 10, 15), date(2025, 4, 15)),)
    assert first.year_fraction == Decimal(90) / Decimal(364)


def test_long_first_stub_splits_into_two_nominal_periods() -> None:
    schedule = build(
        issue_date=date(2025, 1, 15),
        maturity_date=date(2027, 10, 15),
        first_coupon_date=date(2025, 10, 15),
        generation_mode=GenerationMode.FORWARD,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    first = schedule.contractual_periods[0]
    assert first.stub_type == "LONG_FIRST"
    assert first.reference_periods == (
        (date(2024, 10, 15), date(2025, 4, 15)),
        (date(2025, 4, 15), date(2025, 10, 15)),
    )


def test_short_final_stub_and_icma_reference_period() -> None:
    schedule = build(
        maturity_date=date(2027, 5, 15),
        last_coupon_date=date(2027, 1, 15),
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    final = schedule.contractual_periods[-1]
    assert final.stub_type == "SHORT_LAST"
    assert final.reference_periods == ((date(2027, 1, 15), date(2027, 7, 15)),)


def test_long_final_stub_uses_multiple_nominal_periods() -> None:
    schedule = build(
        maturity_date=date(2027, 10, 15),
        last_coupon_date=date(2027, 1, 15),
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    final = schedule.contractual_periods[-1]
    assert final.stub_type == "LONG_LAST"
    assert len(final.reference_periods) == 2


def test_end_of_month_rule_propagates_backward() -> None:
    schedule = build(
        issue_date=date(2024, 1, 31),
        maturity_date=date(2026, 1, 31),
        end_of_month_rule=True,
    )
    assert [p.accrual_end_date for p in schedule.contractual_periods] == [
        date(2024, 7, 31),
        date(2025, 1, 31),
        date(2025, 7, 31),
        date(2026, 1, 31),
    ]


def test_forward_end_of_month_rule_handles_leap_day() -> None:
    schedule = build(
        issue_date=date(2024, 2, 29),
        maturity_date=date(2025, 2, 28),
        frequency=1,
        generation_mode=GenerationMode.FORWARD,
        end_of_month_rule=True,
    )
    assert schedule.contractual_periods[0].accrual_end_date == date(2025, 2, 28)


def test_business_day_adjustment_does_not_change_accrual_dates() -> None:
    holiday = date(2025, 7, 15)
    calendar = standard_calendar("CUSTOM", holidays=[holiday])
    schedule = build(calendar=calendar)
    first = schedule.adjusted_periods[0]
    assert first.contractual_period.accrual_end_date == holiday
    assert first.adjusted_payment_date == date(2025, 7, 16)


def test_modified_following_adjustment_for_month_end_payment() -> None:
    schedule = build(
        issue_date=date(2027, 1, 31),
        maturity_date=date(2027, 7, 31),
        frequency=2,
        business_day_convention=BusinessDayConvention.MODIFIED_FOLLOWING,
    )
    assert schedule.adjusted_periods[-1].adjusted_payment_date == date(2027, 7, 30)


def test_calendar_day_ex_coupon_date() -> None:
    schedule = build(ex_coupon_days=7)
    assert schedule.adjusted_periods[0].ex_coupon_date == date(2025, 7, 8)


def test_business_day_ex_coupon_date() -> None:
    schedule = build(
        ex_coupon_days=3,
        ex_coupon_convention=ExCouponConvention.BUSINESS_DAYS,
    )
    assert schedule.adjusted_periods[0].ex_coupon_date == date(2025, 7, 10)


def test_ex_coupon_excludes_coupon_but_retains_final_principal() -> None:
    schedule = build(ex_coupon_days=7)
    payment = schedule.adjusted_periods[0].adjusted_payment_date
    flows = schedule.get_eligible_cashflows(date(2025, 7, 8))
    first_flow = flows[0]
    assert first_flow.payment_date == payment
    assert first_flow.coupon_amount == Decimal(0)
    assert first_flow.principal_amount == Decimal(0)

    final_ex_date = schedule.adjusted_periods[-1].ex_coupon_date
    assert final_ex_date is not None
    final_flows = schedule.get_eligible_cashflows(final_ex_date)
    final_flow = final_flows[-1]
    assert final_flow.coupon_amount == Decimal(0)
    assert final_flow.principal_amount == FACE


def test_coupon_amount_uses_decimal_year_fraction() -> None:
    schedule = build()
    period = schedule.contractual_periods[0]
    adjusted = schedule.adjusted_periods[0]
    assert adjusted.coupon_amount == FACE * RATE * period.year_fraction
    assert isinstance(period.year_fraction, Decimal)


def test_thirty_e_360_isda_receives_maturity_as_termination_date() -> None:
    schedule = build(
        issue_date=date(2024, 8, 31),
        maturity_date=date(2025, 2, 28),
        frequency=2,
        day_count=DayCountConvention.THIRTY_E_360_ISDA,
    )
    assert schedule.contractual_periods[-1].year_fraction == Decimal(178) / Decimal(360)


@pytest.mark.parametrize("frequency", [1, 2, 4, 12])
def test_supported_coupon_frequencies(frequency: int) -> None:
    schedule = build(frequency=frequency)
    assert schedule.frequency == frequency


@pytest.mark.parametrize("frequency", [0, 3, 6, 52])
def test_unsupported_coupon_frequency_rejected(frequency: int) -> None:
    with pytest.raises(ValueError):
        build(frequency=frequency)


def test_reversed_or_equal_maturity_rejected() -> None:
    with pytest.raises(ValueError):
        build(maturity_date=date(2025, 1, 15))


def test_invalid_ex_coupon_days_rejected() -> None:
    with pytest.raises(ValueError):
        build(ex_coupon_days=-1)


def test_market_specific_ex_coupon_requires_provider() -> None:
    with pytest.raises(ValueError, match="market-specific provider"):
        build(ex_coupon_days=3, ex_coupon_convention=ExCouponConvention.MARKET_SPECIFIC)


def test_explicit_coupon_dates_must_be_ordered() -> None:
    with pytest.raises(ValueError):
        build(first_coupon_date=date(2026, 1, 15), last_coupon_date=date(2025, 7, 15))
