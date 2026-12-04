from datetime import date  # noqa: I001
from decimal import Decimal

import pytest

from bondforge.calendars import standard_calendar
from bondforge.enums import CompoundingFrequency, InstrumentType
from bondforge.instruments import Bond
from bondforge.pricing import price_bond


CALENDAR = standard_calendar("CUSTOM")


def fixed_bond(**overrides):
    values = {
        "bond_id": "FIXED-5Y",
        "instrument_type": InstrumentType.FIXED_RATE,
        "face_value": "1000",
        "coupon_rate": "0.05",
        "issue_date": date(2025, 1, 15),
        "maturity_date": date(2027, 1, 15),
        "coupon_frequency": 2,
        "day_count": "ACT_ACT_ICMA",
        "business_day_convention": "FOLLOWING",
        "calendar": "CUSTOM",
        "currency": "USD",
    }
    values.update(overrides)
    return Bond(**values)


def test_par_bond_at_coupon_rate_is_near_face_value():
    bond = fixed_bond()
    result = price_bond(
        bond,
        date(2025, 1, 15),
        Decimal("0.05"),
        CompoundingFrequency.SEMIANNUAL,
        calendar=CALENDAR,
    )
    assert result.dirty_price == Decimal("1000.00")
    assert result.clean_price + result.accrued_interest == result.dirty_price


def test_dirty_clean_accrued_identity_is_exact_after_rounding():
    bond = fixed_bond()
    result = price_bond(
        bond, date(2025, 4, 15), "0.06", "SEMIANNUAL", calendar=CALENDAR
    )
    assert result.dirty_price == result.clean_price + result.accrued_interest
    assert result.accrued_interest > 0


def test_higher_yield_reduces_dirty_price():
    bond = fixed_bond()
    low = price_bond(bond, date(2025, 1, 15), "0.03", "SEMIANNUAL", calendar=CALENDAR)
    high = price_bond(bond, date(2025, 1, 15), "0.07", "SEMIANNUAL", calendar=CALENDAR)
    assert high.dirty_price < low.dirty_price


def test_zero_coupon_has_only_final_principal_cashflow():
    bond = fixed_bond(
        instrument_type=InstrumentType.ZERO_COUPON,
        coupon_rate="0",
        maturity_date=date(2027, 1, 15),
    )
    result = price_bond(bond, date(2025, 1, 15), "0.04", "ANNUAL", calendar=CALENDAR)
    assert len(result.cash_flows) == 1
    assert result.cash_flows[0].coupon_amount == 0
    assert result.cash_flows[0].principal_amount == Decimal("1000")
    assert result.dirty_price < Decimal("1000")


def test_negative_yield_is_supported_inside_periodic_domain():
    bond = fixed_bond()
    result = price_bond(
        bond, date(2025, 1, 15), "-0.005", "SEMIANNUAL", calendar=CALENDAR
    )
    assert result.dirty_price > Decimal("1000")


@pytest.mark.parametrize("yield_rate", ["-2", "-2.1"])
def test_periodic_yield_domain_is_enforced(yield_rate):
    bond = fixed_bond()
    with pytest.raises(ValueError, match="yield_rate must be greater"):
        price_bond(bond, date(2025, 1, 15), yield_rate, "SEMIANNUAL", calendar=CALENDAR)


def test_continuous_compounding_is_supported():
    bond = fixed_bond(instrument_type=InstrumentType.ZERO_COUPON, coupon_rate="0")
    result = price_bond(
        bond, date(2025, 1, 15), "0.04", "CONTINUOUS", calendar=CALENDAR
    )
    assert result.dirty_price > 0


def test_ex_coupon_excludes_coupon_but_preserves_final_principal():
    bond = fixed_bond(ex_coupon_days=7, ex_coupon_convention="CALENDAR_DAYS")
    result = price_bond(
        bond, date(2027, 1, 10), "0.05", "SEMIANNUAL", calendar=CALENDAR
    )
    assert len(result.cash_flows) == 1
    assert result.cash_flows[0].coupon_amount == 0
    assert result.cash_flows[0].principal_amount == Decimal("1000")
    assert result.accrued_interest < 0


def test_ex_coupon_days_override_is_applied_to_schedule():
    bond = fixed_bond(ex_coupon_days=0)
    result = price_bond(
        bond,
        date(2027, 1, 10),
        "0.05",
        "SEMIANNUAL",
        calendar=CALENDAR,
        ex_coupon_days=7,
    )
    assert len(result.cash_flows) == 1
    assert result.cash_flows[0].principal_amount == Decimal("1000")
