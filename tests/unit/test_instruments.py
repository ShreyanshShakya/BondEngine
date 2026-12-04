from datetime import date
from decimal import Decimal

import pytest

from bondforge.enums import InstrumentType
from bondforge.exceptions import UnsupportedCurrencyError
from bondforge.instruments import Bond


def make_bond(**overrides):
    values = {
        "bond_id": "TEST-1",
        "instrument_type": InstrumentType.FIXED_RATE,
        "face_value": Decimal("1000"),
        "coupon_rate": Decimal("0.05"),
        "issue_date": date(2025, 1, 15),
        "maturity_date": date(2027, 1, 15),
        "coupon_frequency": 2,
        "day_count": "ACT_365_FIXED",
        "business_day_convention": "FOLLOWING",
        "calendar": "CUSTOM",
        "currency": " usd ",
    }
    values.update(overrides)
    return Bond(**values)


def test_bond_normalizes_enum_decimal_and_currency_fields():
    bond = make_bond()
    assert bond.currency == "USD"
    assert bond.face_value == Decimal("1000")
    assert bond.coupon_frequency.value == 2


@pytest.mark.parametrize(
    "changes",
    [
        {"face_value": "0"},
        {"coupon_rate": "0"},
        {"maturity_date": date(2025, 1, 15)},
        {"currency": "ZZZ"},
        {"ex_coupon_days": 31},
    ],
)
def test_invalid_bond_inputs_are_rejected(changes):
    with pytest.raises((ValueError, UnsupportedCurrencyError)):
        make_bond(**changes)


def test_zero_coupon_requires_zero_rate():
    with pytest.raises(ValueError, match="coupon_rate = 0"):
        make_bond(instrument_type=InstrumentType.ZERO_COUPON)
    bond = make_bond(instrument_type=InstrumentType.ZERO_COUPON, coupon_rate="0")
    assert bond.coupon_rate == Decimal(0)
