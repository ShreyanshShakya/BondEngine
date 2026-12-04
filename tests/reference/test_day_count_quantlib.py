"""Independent QuantLib 1.44 reference comparisons for production day-count code."""

from __future__ import annotations

from datetime import date

import pytest

from bondforge.day_count import year_fraction
from bondforge.enums import DayCountConvention

from importlib import import_module

try:
    ql = import_module("QuantLib")
except ImportError:
    pytest.skip("QuantLib reference extra is not installed", allow_module_level=True)


def qdate(value: date):
    return ql.Date(value.day, value.month, value.year)


def d(value: str) -> date:
    return date.fromisoformat(value)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2023-06-15", "2025-06-15"),
        ("2024-01-01", "2025-01-01"),
        ("2024-02-28", "2024-03-01"),
        ("2020-12-31", "2021-01-01"),
        ("2025-01-01", "2025-12-31"),
    ],
)
def test_act_act_isda_matches_quantlib(start: str, end: str) -> None:
    actual = year_fraction(d(start), d(end), DayCountConvention.ACT_ACT_ISDA)
    expected = ql.ActualActual(ql.ActualActual.ISDA).yearFraction(qdate(d(start)), qdate(d(end)))
    assert float(actual) == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2023-06-15", "2025-06-15"),
        ("2024-01-01", "2025-01-01"),
        ("2024-02-28", "2024-03-01"),
        ("2025-01-01", "2025-12-31"),
    ],
)
def test_act_360_matches_quantlib(start: str, end: str) -> None:
    actual = year_fraction(d(start), d(end), DayCountConvention.ACT_360)
    expected = ql.Actual360().yearFraction(qdate(d(start)), qdate(d(end)))
    assert float(actual) == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2023-06-15", "2025-06-15"),
        ("2024-01-01", "2025-01-01"),
        ("2024-02-28", "2024-03-01"),
        ("2025-01-01", "2025-12-31"),
    ],
)
def test_act_365_fixed_matches_quantlib(start: str, end: str) -> None:
    actual = year_fraction(d(start), d(end), DayCountConvention.ACT_365_FIXED)
    expected = ql.Actual365Fixed().yearFraction(qdate(d(start)), qdate(d(end)))
    assert float(actual) == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2025-01-31", "2025-02-28"),
        ("2025-01-30", "2025-02-28"),
        ("2025-02-01", "2025-02-28"),
        ("2025-02-28", "2025-03-31"),
        ("2024-02-29", "2024-03-31"),
        ("2025-01-31", "2025-03-31"),
        ("2024-01-30", "2024-02-29"),
        ("2025-08-31", "2026-02-28"),
        ("2024-02-29", "2025-02-28"),
    ],
)
def test_30_360_us_matches_quantlib_usa(start: str, end: str) -> None:
    actual = year_fraction(d(start), d(end), DayCountConvention.THIRTY_360_US)
    expected = ql.Thirty360(ql.Thirty360.USA).yearFraction(qdate(d(start)), qdate(d(end)))
    assert float(actual) == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2025-01-31", "2025-02-28"),
        ("2025-02-28", "2025-03-31"),
        ("2024-02-29", "2024-03-31"),
        ("2025-01-30", "2025-05-31"),
        ("2025-08-31", "2026-02-28"),
    ],
)
def test_30e_360_european_matches_quantlib(start: str, end: str) -> None:
    actual = year_fraction(d(start), d(end), DayCountConvention.THIRTY_E_360)
    expected = ql.Thirty360(ql.Thirty360.European).yearFraction(qdate(d(start)), qdate(d(end)))
    assert float(actual) == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize(
    ("start", "end", "termination"),
    [
        ("2025-01-31", "2025-02-28", "2025-12-31"),
        ("2025-01-31", "2025-02-28", "2025-02-28"),
        ("2025-02-01", "2025-02-28", "2025-12-31"),
        ("2025-02-01", "2025-02-28", "2025-02-28"),
        ("2024-02-01", "2024-02-29", "2024-12-31"),
        ("2024-02-01", "2024-02-29", "2024-02-29"),
        ("2025-02-28", "2025-03-31", "2025-12-31"),
        ("2024-02-29", "2024-03-31", "2024-12-31"),
        ("2025-03-31", "2025-05-01", "2025-12-31"),
        ("2025-01-30", "2025-02-28", "2025-12-31"),
        ("2025-01-31", "2025-03-31", "2025-03-31"),
    ],
)
def test_30e_360_isda_matches_quantlib_with_termination_date(
    start: str, end: str, termination: str
) -> None:
    actual = year_fraction(
        d(start),
        d(end),
        DayCountConvention.THIRTY_E_360_ISDA,
        termination_date=d(termination),
    )
    counter = ql.Thirty360(ql.Thirty360.ISDA, qdate(d(termination)))
    expected = counter.yearFraction(qdate(d(start)), qdate(d(end)))
    assert float(actual) == pytest.approx(expected, abs=1e-13)


@pytest.mark.parametrize(
    ("accrual_start", "accrual_end", "references", "frequency"),
    [
        ("2025-01-15", "2025-07-15", [("2025-01-15", "2025-07-15")], 2),
        ("2025-01-15", "2025-04-15", [("2024-10-15", "2025-04-15")], 2),
        (
            "2002-08-15",
            "2003-07-15",
            [("2002-07-15", "2003-01-15"), ("2003-01-15", "2003-07-15")],
            2,
        ),
        (
            "2025-01-15",
            "2025-05-15",
            [("2025-01-15", "2025-04-15"), ("2025-04-15", "2025-07-15")],
            4,
        ),
    ],
)
def test_act_act_icma_matches_quantlib_bond_reference_periods(
    accrual_start: str,
    accrual_end: str,
    references: list[tuple[str, str]],
    frequency: int,
) -> None:
    ref_dates = [(d(start), d(end)) for start, end in references]
    actual = year_fraction(
        d(accrual_start),
        d(accrual_end),
        DayCountConvention.ACT_ACT_ICMA,
        reference_periods=ref_dates,
        frequency=frequency,
    )
    counter = ql.ActualActual(ql.ActualActual.Bond)
    expected = 0.0
    for ref_start, ref_end in ref_dates:
        segment_start = max(d(accrual_start), ref_start)
        segment_end = min(d(accrual_end), ref_end)
        if segment_start < segment_end:
            expected += counter.yearFraction(
                qdate(segment_start), qdate(segment_end), qdate(ref_start), qdate(ref_end)
            )
    assert float(actual) == pytest.approx(expected, abs=1e-13)

