import math
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from bondforge import Bond, HolidayCalendar, price_bond, price_bond_from_curve
from bondforge.enums import CurveType, InstrumentType
from bondforge.exceptions import BondValidationError
from bondforge.market_data import (
    CurveNotFoundError,
    CurveRegistry,
    CurveValidationError,
    ExtrapolationError,
    build_curve,
    parse_tenor,
    validate_curve,
)


VALUATION = date(2025, 1, 1)


def zero_curve(**overrides):
    values = {
        "curve_id": "USD-OIS",
        "currency": " usd ",
        "valuation_date": VALUATION,
        "curve_type": CurveType.ZERO_RATES,
        "nodes": [("1Y", "0.03"), ("2Y", "0.035"), ("5Y", "0.04")],
        "day_count": "ACT_365_FIXED",
        "interpolation": "LINEAR_ZERO",
        "compounding": "CONTINUOUS",
        "source": "TEST",
        "timestamp": datetime(2025, 1, 1, tzinfo=timezone.utc),
    }
    values.update(overrides)
    return build_curve(**values)


def zero_bond(**overrides):
    values = {
        "bond_id": "ZC-2Y",
        "instrument_type": InstrumentType.ZERO_COUPON,
        "face_value": "1000",
        "coupon_rate": "0",
        "issue_date": date(2025, 1, 1),
        "maturity_date": date(2027, 1, 1),
        "coupon_frequency": 1,
        "day_count": "ACT_365_FIXED",
        "business_day_convention": "FOLLOWING",
        "calendar": "CUSTOM",
        "currency": "USD",
    }
    values.update(overrides)
    return Bond(**values)


def test_tenor_parser_supports_days_weeks_months_and_years():
    assert parse_tenor(VALUATION, "1D") == date(2025, 1, 2)
    assert parse_tenor(VALUATION, "2W") == date(2025, 1, 15)
    assert parse_tenor(VALUATION, "3M") == date(2025, 4, 1)
    assert parse_tenor(VALUATION, "2Y") == date(2027, 1, 1)
    with pytest.raises(ValueError):
        parse_tenor(VALUATION, "0M")
    with pytest.raises(ValueError):
        parse_tenor(VALUATION, "1Q")


def test_zero_rate_curve_builds_discount_factors_and_origin_anchor():
    curve = zero_curve()
    assert curve.identity.currency == "USD"
    assert curve.discount_factor(0.0) == 1.0
    assert curve.discount_factor(1.0) == pytest.approx(math.exp(-0.03), abs=1e-12)
    assert curve.discount_factor(1.5) == pytest.approx(
        math.exp(-0.0325 * 1.5), abs=1e-12
    )
    assert curve.zero_rate(1.5) == pytest.approx(0.0325, abs=1e-12)
    assert len(curve.forward_rates) == 2


def test_nodes_are_sorted_by_pillar_and_negative_rates_are_supported():
    curve = zero_curve(
        nodes=[("2Y", "-0.005"), ("1Y", "-0.01")],
        compounding="SEMIANNUAL",
    )
    assert [node.tenor for node in curve.nodes] == ["1Y", "2Y"]
    assert curve.discount_factors[1] > curve.discount_factors[0]
    assert curve.discount_factor(1.5) > 1.0
    assert curve.forward_rates[0] < 0


def test_discount_factor_curve_accepts_values_above_one_and_linear_interpolation():
    curve = zero_curve(
        curve_type=CurveType.DISCOUNT_FACTORS,
        nodes=[("1Y", "1.02"), ("2Y", "1.05")],
        interpolation="LINEAR_DF",
        compounding=None,
    )
    assert curve.discount_factor(0.0) == 1.0
    assert curve.discount_factor(0.5) == pytest.approx(1.01)
    assert curve.discount_factor(1.5) == pytest.approx(1.035)
    assert curve.zero_rate(1.0) < 0


def test_log_linear_discount_interpolation_and_short_end_rule():
    curve = zero_curve(
        curve_type=CurveType.DISCOUNT_FACTORS,
        nodes=[("1Y", "0.96"), ("2Y", "0.90")],
        interpolation="LOG_LINEAR_DF",
    )
    assert curve.discount_factor(0.5) == pytest.approx(0.96**0.5)
    assert curve.discount_factor(1.5) == pytest.approx((0.96 * 0.90) ** 0.5)


def test_cubic_spline_interpolates_zero_rates():
    curve = zero_curve(interpolation="CUBIC_SPLINE")
    assert curve.discount_factor(1.5) > 0
    assert curve.zero_rate(1.5) == pytest.approx(0.0325, abs=1e-5)


def test_extrapolation_is_rejected_but_last_pillar_is_inclusive():
    curve = zero_curve()
    assert curve.discount_factor(curve.max_pillar_time) == pytest.approx(
        curve.discount_factors[-1]
    )
    with pytest.raises(ExtrapolationError, match="EXTRAPOLATION_NOT_ALLOWED"):
        curve.discount_factor(curve.max_pillar_time + 0.0001)
    with pytest.raises(ValueError, match="negative time"):
        curve.discount_factor(-0.1)


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"nodes": [("1Y", "0.03")]}, "INSUFFICIENT_NODES"),
        ({"nodes": [("1Y", "0.03"), ("1Y", "0.04")]}, "DUPLICATE_TENOR"),
        ({"nodes": [("1Y", "0.03"), ("12M", "0.04")]}, "UNORDERED_PILLARS"),
        ({"nodes": [("1Y", "-1.0"), ("2Y", "0.04")]}, "INVALID_VALUE"),
        (
            {
                "curve_type": CurveType.DISCOUNT_FACTORS,
                "nodes": [("1Y", "0"), ("2Y", "0.9")],
                "interpolation": "LINEAR_DF",
                "compounding": None,
            },
            "NON_POSITIVE_DF",
        ),
        ({"currency": "ZZZ"}, "INVALID_CURRENCY"),
        ({"compounding": None}, "INVALID_COMPOUNDING"),
        ({"interpolation": "FLAT_FORWARD"}, "UNSUPPORTED_INTERPOLATION"),
    ],
)
def test_curve_validation_reports_machine_readable_error_codes(changes, code):
    values = {
        "curve_id": "VALIDATION",
        "currency": "USD",
        "valuation_date": VALUATION,
        "curve_type": CurveType.ZERO_RATES,
        "nodes": [("1Y", "0.03"), ("2Y", "0.04")],
        "day_count": "ACT_365_FIXED",
        "interpolation": "LINEAR_ZERO",
        "compounding": "ANNUAL",
    }
    values.update(changes)
    result = validate_curve(**values)
    assert not result.valid
    assert any(error.startswith(f"{code}:") for error in result.errors)
    with pytest.raises(CurveValidationError):
        build_curve(**values)


def test_registry_crud_and_duplicate_protection():
    curve = zero_curve()
    registry = CurveRegistry()
    registry.add(curve)
    assert registry.get("USD-OIS") is curve
    assert registry.list_curves() == (curve.identity,)
    with pytest.raises(ValueError, match="already exists"):
        registry.add(curve)
    registry.remove("USD-OIS")
    assert registry.list_curves() == ()
    with pytest.raises(CurveNotFoundError):
        registry.get("USD-OIS")


def test_curve_pricing_uses_valuation_to_settlement_discount_factor_ratio():
    curve = zero_curve(
        curve_type=CurveType.DISCOUNT_FACTORS,
        nodes=[("1Y", "0.96"), ("2Y", "0.90")],
        interpolation="LINEAR_DF",
        compounding=None,
    )
    registry = CurveRegistry()
    registry.add(curve)
    bond = zero_bond()
    result = price_bond_from_curve(
        bond,
        date(2026, 1, 1),
        "USD-OIS",
        curve_registry=registry,
        calendar=HolidayCalendar(code="CUSTOM"),
    )
    assert result.dirty_price == Decimal("937.50")
    assert result.pricing_method == "CURVE_BASED"
    assert result.discount_curve_id == "USD-OIS"
    assert result.clean_price == result.dirty_price


def test_flat_curve_matches_yield_pricing_after_valuation_date():
    bond = Bond(
        bond_id="FIXED-FLAT",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value="1000",
        coupon_rate="0.05",
        issue_date=date(2025, 1, 15),
        maturity_date=date(2027, 1, 15),
        coupon_frequency=2,
        day_count="ACT_365_FIXED",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )
    settlement = date(2025, 4, 15)
    valuation = date(2025, 3, 1)
    curve = zero_curve(
        curve_id="FLAT-5",
        valuation_date=valuation,
        nodes=[("1Y", "0.05"), ("3Y", "0.05")],
        day_count="ACT_365_FIXED",
        compounding="SEMIANNUAL",
    )
    registry = CurveRegistry()
    registry.add(curve)
    curve_result = price_bond_from_curve(
        bond,
        settlement,
        "FLAT-5",
        curve_registry=registry,
        calendar=HolidayCalendar(code="CUSTOM"),
    )
    yield_result = price_bond(
        bond,
        settlement,
        "0.05",
        "SEMIANNUAL",
        calendar=HolidayCalendar(code="CUSTOM"),
    )
    assert abs(curve_result.dirty_price - yield_result.dirty_price) <= Decimal("0.01")
    assert abs(curve_result.clean_price - yield_result.clean_price) <= Decimal("0.01")
    assert curve_result.accrued_interest == yield_result.accrued_interest


def test_curve_pricing_rejects_pre_valuation_settlement_and_currency_mismatch():
    curve = zero_curve()
    registry = CurveRegistry()
    registry.add(curve)
    with pytest.raises(ValueError, match="before curve valuation date"):
        price_bond_from_curve(
            zero_bond(issue_date=date(2024, 12, 1)),
            date(2024, 12, 15),
            "USD-OIS",
            curve_registry=registry,
            calendar=HolidayCalendar(code="CUSTOM"),
        )
    with pytest.raises(BondValidationError, match="currency"):
        price_bond_from_curve(
            zero_bond(currency="EUR"),
            date(2025, 1, 1),
            "USD-OIS",
            curve_registry=registry,
            calendar=HolidayCalendar(code="CUSTOM"),
        )
