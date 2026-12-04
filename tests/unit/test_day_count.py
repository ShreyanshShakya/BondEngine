"""Unit and property tests for the seven production day-count conventions."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from bondforge.day_count import (
    year_fraction,
    year_fraction_30_360_us,
    year_fraction_30e_360,
    year_fraction_30e_360_isda,
    year_fraction_act_360,
    year_fraction_act_365_fixed,
    year_fraction_act_act_icma,
    year_fraction_act_act_isda,
)
from bondforge.enums import DayCountConvention


def d(value: str) -> date:
    return date.fromisoformat(value)


class TestActualConventions:
    def test_act_act_isda_regular_calendar_year(self) -> None:
        assert year_fraction_act_act_isda(d("2025-01-01"), d("2026-01-01")) == Decimal(1)

    def test_act_act_isda_leap_year(self) -> None:
        assert year_fraction_act_act_isda(d("2024-01-01"), d("2025-01-01")) == Decimal(1)

    def test_act_act_isda_splits_at_new_year(self) -> None:
        actual = year_fraction_act_act_isda(d("2023-07-01"), d("2024-07-01"))
        expected = Decimal(184) / Decimal(365) + Decimal(182) / Decimal(366)
        assert actual == expected

    def test_act_act_isda_multi_year(self) -> None:
        actual = year_fraction_act_act_isda(d("2023-06-15"), d("2025-06-15"))
        expected = (Decimal(200) / Decimal(365)) + Decimal(1) + (Decimal(165) / Decimal(365))
        assert actual == expected

    def test_act_360_uses_half_open_actual_days(self) -> None:
        assert year_fraction_act_360(d("2025-01-01"), d("2025-02-01")) == Decimal(31) / 360

    def test_act_365_fixed_uses_365_even_in_leap_year(self) -> None:
        assert year_fraction_act_365_fixed(d("2024-01-01"), d("2025-01-01")) == Decimal(366) / 365

    def test_actual_conventions_equal_dates_return_zero(self) -> None:
        same = d("2024-02-29")
        assert year_fraction_act_act_isda(same, same) == 0
        assert year_fraction_act_360(same, same) == 0
        assert year_fraction_act_365_fixed(same, same) == 0


class TestActActIcma:
    def test_regular_semiannual_coupon_period(self) -> None:
        start, end = d("2025-01-15"), d("2025-07-15")
        assert year_fraction_act_act_icma(start, end, [(start, end)], 2) == Decimal("0.5")

    def test_short_first_stub_uses_full_nominal_period(self) -> None:
        actual = year_fraction_act_act_icma(
            d("2025-01-15"), d("2025-04-15"), [(d("2024-10-15"), d("2025-04-15"))], 2
        )
        assert actual == Decimal(90) / (Decimal(182) * 2)

    def test_long_first_stub_uses_each_reference_denominator(self) -> None:
        actual = year_fraction_act_act_icma(
            d("2002-08-15"),
            d("2003-07-15"),
            [(d("2002-07-15"), d("2003-01-15")), (d("2003-01-15"), d("2003-07-15"))],
            2,
        )
        expected = Decimal(153) / (Decimal(184) * 2) + Decimal(181) / (Decimal(181) * 2)
        assert actual == expected

    def test_long_final_stub_splits_across_quasi_periods(self) -> None:
        actual = year_fraction_act_act_icma(
            d("2025-01-15"),
            d("2025-05-15"),
            [(d("2025-01-15"), d("2025-04-15")), (d("2025-04-15"), d("2025-07-15"))],
            4,
        )
        expected = Decimal(1) / 4 + Decimal(30) / (Decimal(91) * 4)
        assert actual == expected

    def test_equal_dates_return_zero_without_reference_periods(self) -> None:
        same = d("2025-01-01")
        assert year_fraction_act_act_icma(same, same, [], 2) == 0

    @pytest.mark.parametrize("frequency", [0, 3, 6, 52, True])
    def test_rejects_unsupported_frequency(self, frequency: int) -> None:
        with pytest.raises(ValueError, match="frequency"):
            year_fraction_act_act_icma(
                d("2025-01-01"),
                d("2025-02-01"),
                [(d("2025-01-01"), d("2025-07-01"))],
                frequency,
            )

    def test_rejects_missing_reference_periods(self) -> None:
        with pytest.raises(ValueError, match="requires nominal reference periods"):
            year_fraction_act_act_icma(d("2025-01-01"), d("2025-02-01"), [], 2)

    @pytest.mark.parametrize(
        "periods",
        [
            [(d("2025-01-01"), d("2025-02-01")), (d("2025-01-15"), d("2025-03-01"))],
            [(d("2025-02-01"), d("2025-03-01")), (d("2025-01-01"), d("2025-02-01"))],
            [(d("2025-01-01"), d("2025-01-15")), (d("2025-01-16"), d("2025-03-01"))],
        ],
    )
    def test_rejects_overlapping_out_of_order_or_gapped_periods(
        self, periods: list[tuple[date, date]]
    ) -> None:
        with pytest.raises(ValueError):
            year_fraction_act_act_icma(d("2025-01-01"), d("2025-03-01"), periods, 2)

    def test_rejects_incomplete_coverage(self) -> None:
        with pytest.raises(ValueError, match="cover accrual end"):
            year_fraction_act_act_icma(
                d("2025-01-01"), d("2025-03-01"), [(d("2025-01-01"), d("2025-02-01"))], 2
            )


class TestThirty360US:
    @pytest.mark.parametrize(
        ("start", "end", "numerator"),
        [
            ("2025-01-31", "2025-02-28", 28),
            ("2025-01-30", "2025-02-28", 28),
            ("2025-02-01", "2025-02-28", 27),
            ("2025-02-28", "2025-03-31", 30),
            ("2024-02-29", "2024-03-31", 30),
            ("2025-02-28", "2025-02-28", 0),
            ("2025-02-01", "2025-02-28", 27),
            ("2025-01-30", "2025-02-28", 28),
            ("2024-01-30", "2024-02-29", 29),
            ("2025-01-31", "2025-03-31", 60),
        ],
    )
    def test_quantlib_usa_boundary_cases(self, start: str, end: str, numerator: int) -> None:
        assert year_fraction_30_360_us(d(start), d(end)) == Decimal(numerator) / 360


class TestThirtyE360:
    def test_european_caps_both_day_numbers(self) -> None:
        assert year_fraction_30e_360(d("2025-01-31"), d("2025-03-31")) == Decimal(60) / 360

    def test_european_february_end_is_not_special(self) -> None:
        assert year_fraction_30e_360(d("2025-02-28"), d("2025-03-31")) == Decimal(32) / 360


class TestThirtyE360ISDA:
    @pytest.mark.parametrize(
        ("start", "end", "termination", "numerator"),
        [
            ("2025-01-31", "2025-02-28", "2025-12-31", 30),
            ("2025-01-31", "2025-02-28", "2025-02-28", 28),
            ("2025-02-01", "2025-02-28", "2025-12-31", 29),
            ("2025-02-01", "2025-02-28", "2025-02-28", 27),
            ("2024-02-01", "2024-02-29", "2024-12-31", 29),
            ("2024-02-01", "2024-02-29", "2024-02-29", 28),
            ("2025-02-28", "2025-03-31", "2025-12-31", 30),
            ("2024-02-29", "2024-03-31", "2024-12-31", 30),
            ("2025-03-31", "2025-05-01", "2025-12-31", 31),
            ("2025-01-30", "2025-02-28", "2025-12-31", 30),
            ("2025-01-31", "2025-03-31", "2025-03-31", 60),
            ("2025-01-31", "2025-01-31", "2025-01-31", 0),
        ],
    )
    def test_isda_2006_section_4_16h_cases(
        self, start: str, end: str, termination: str, numerator: int
    ) -> None:
        assert year_fraction_30e_360_isda(
            d(start), d(end), termination_date=d(termination)
        ) == Decimal(numerator) / 360

    def test_requires_contractual_termination_date(self) -> None:
        with pytest.raises(ValueError, match="termination_date"):
            year_fraction(
                d("2025-01-31"), d("2025-02-28"), DayCountConvention.THIRTY_E_360_ISDA
            )

    def test_rejects_termination_date_before_period_end(self) -> None:
        with pytest.raises(ValueError, match="on or after"):
            year_fraction_30e_360_isda(
                d("2025-01-01"), d("2025-02-01"), termination_date=d("2025-01-31")
            )


class TestDispatcherAndValidation:
    @pytest.mark.parametrize("convention", list(DayCountConvention))
    def test_equal_dates_return_zero_for_every_convention(
        self, convention: DayCountConvention
    ) -> None:
        same = d("2025-01-31")
        kwargs: dict[str, object] = {}
        if convention is DayCountConvention.ACT_ACT_ICMA:
            kwargs = {"reference_periods": [(same, d("2025-07-31"))], "frequency": 2}
        elif convention is DayCountConvention.THIRTY_E_360_ISDA:
            kwargs = {"termination_date": same}
        assert year_fraction(same, same, convention, **kwargs) == 0

    @pytest.mark.parametrize("convention", list(DayCountConvention))
    def test_rejects_reversed_dates(self, convention: DayCountConvention) -> None:
        with pytest.raises(ValueError, match="less than or equal"):
            if convention is DayCountConvention.ACT_ACT_ICMA:
                year_fraction(
                    d("2025-02-01"),
                    d("2025-01-01"),
                    convention,
                    reference_periods=[(d("2025-01-01"), d("2025-07-01"))],
                    frequency=2,
                )
            elif convention is DayCountConvention.THIRTY_E_360_ISDA:
                year_fraction(
                    d("2025-02-01"),
                    d("2025-01-01"),
                    convention,
                    termination_date=d("2025-12-31"),
                )
            else:
                year_fraction(d("2025-02-01"), d("2025-01-01"), convention)

    def test_dispatcher_accepts_enum_and_string(self) -> None:
        start, end = d("2025-01-01"), d("2025-02-01")
        assert year_fraction(start, end, "ACT_360") == year_fraction_act_360(start, end)

    def test_rejects_unknown_convention(self) -> None:
        with pytest.raises(ValueError, match="Unsupported day-count convention"):
            year_fraction(d("2025-01-01"), d("2025-02-01"), "ACT_30_360")

    def test_rejects_datetime_inputs(self) -> None:
        with pytest.raises(TypeError, match="datetime.date"):
            year_fraction_act_360(__import__("datetime").datetime(2025, 1, 1), d("2025-02-01"))


@settings(max_examples=100, deadline=None)
@given(
    start=st.dates(min_value=date(1901, 1, 1), max_value=date(2089, 12, 31)),
    days=st.integers(min_value=0, max_value=3650),
)
def test_act_act_isda_matches_independent_day_enumeration(start: date, days: int) -> None:
    end = start + timedelta(days=days)
    actual = year_fraction_act_act_isda(start, end)
    counts: dict[int, int] = {}
    for offset in range(days):
        day = start + timedelta(days=offset)
        counts[day.year] = counts.get(day.year, 0) + 1
    oracle = sum(
        Decimal(count) / (366 if __import__("calendar").isleap(year) else 365)
        for year, count in counts.items()
    )
    assert abs(actual - oracle) < Decimal("1e-25")


@settings(max_examples=100, deadline=None)
@given(
    start=st.dates(min_value=date(1990, 1, 1), max_value=date(2070, 1, 1)),
    first_days=st.integers(min_value=1, max_value=180),
    second_days=st.integers(min_value=1, max_value=180),
)
def test_icma_matches_independent_daywise_reference_oracle(
    start: date, first_days: int, second_days: int
) -> None:
    middle = start + timedelta(days=first_days)
    end = middle + timedelta(days=second_days)
    references = [(start, middle), (middle, end)]
    actual = year_fraction_act_act_icma(start, end, references, 2)
    counts = [first_days, second_days]
    oracle = sum(
        Decimal(count) / (Decimal((ref_end - ref_start).days) * 2)
        for count, (ref_start, ref_end) in zip(counts, references, strict=True)
    )
    assert actual == oracle

