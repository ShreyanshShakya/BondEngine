"""Tests for bundled, source-attributed market holiday datasets."""

from datetime import date

import pytest

from bondforge.calendars import CalendarDataRangeError, official_calendar
from bondforge.enums import CalendarCode


@pytest.mark.parametrize(
    ("code", "expected_name", "expected_end"),
    [
        (
            CalendarCode.US,
            "US Fixed Income (SIFMA full-close recommendations)",
            date(2027, 12, 31),
        ),
        (CalendarCode.UK, "UK England and Wales Bank Holidays", date(2028, 12, 31)),
        (CalendarCode.TARGET, "TARGET closing days", date(2028, 12, 31)),
    ],
)
def test_official_dataset_metadata_and_coverage(
    code: CalendarCode, expected_name: str, expected_end: date
) -> None:
    calendar = official_calendar(code)

    assert calendar.name == expected_name
    assert calendar.data_source is not None
    assert calendar.data_version == "2026.2"
    assert calendar.valid_from == date(2024, 1, 1)
    assert calendar.valid_through == expected_end
    assert calendar.holidays


def test_us_sifma_full_closes_and_early_close_treatment() -> None:
    calendar = official_calendar("US")

    assert not calendar.is_business_day(date(2024, 1, 15))
    assert not calendar.is_business_day(date(2025, 4, 18))
    # The unscheduled Carter National Day of Mourning was an early close, not a full close.
    assert calendar.is_business_day(date(2025, 1, 9))
    assert not calendar.is_business_day(date(2026, 1, 19))
    assert not calendar.is_business_day(date(2027, 3, 26))
    # SIFMA's 2026 Good Friday recommendation is an early close, not a full close.
    assert calendar.is_business_day(date(2026, 4, 3))


def test_uk_calendar_uses_england_and_wales_bank_holidays() -> None:
    calendar = official_calendar("UK")

    assert not calendar.is_business_day(date(2024, 3, 29))
    assert not calendar.is_business_day(date(2026, 4, 3))
    assert not calendar.is_business_day(date(2027, 12, 28))
    assert calendar.is_business_day(date(2027, 3, 17))


def test_target_uses_only_ecb_marked_target_closing_days() -> None:
    calendar = official_calendar("TARGET")

    assert not calendar.is_business_day(date(2024, 3, 29))
    assert not calendar.is_business_day(date(2027, 3, 26))
    assert not calendar.is_business_day(date(2027, 3, 29))
    # Ascension Day is an ECB public holiday but is not marked as a TARGET close.
    assert calendar.is_business_day(date(2027, 5, 6))


def test_official_calendar_fails_closed_outside_published_coverage() -> None:
    calendar = official_calendar("US")

    with pytest.raises(CalendarDataRangeError, match="outside that range"):
        calendar.is_business_day(date(2028, 1, 3))


def test_custom_calendar_has_no_bundled_official_dataset() -> None:
    with pytest.raises(ValueError, match="no bundled official"):
        official_calendar("CUSTOM")
