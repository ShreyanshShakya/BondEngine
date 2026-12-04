"""Tests for the ISO 4217 currency precision registry."""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from bondforge.currencies import (
    DEFAULT_CURRENCY_REGISTRY,
    CurrencyPrecisionRegistry,
    load_default_currency_registry,
    normalize_currency_code,
    round_monetary,
)
from bondforge.exceptions import (
    CurrencyPrecisionConfigError,
    InvalidCurrencyError,
    UnsupportedCurrencyError,
)


def baseline_document(
    currencies: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": {
            "standard": "ISO 4217",
            "maintenance_agency": "SIX Financial Information AG",
            "list": "List One: Current Currency & Funds",
            "source_revision_date": "2026-09-17",
            "retrieved_date": "2026-12-04",
            "source_url": (
                "https://www.six-group.com/dam/download/financial-information/"
                "data-center/iso-currrency/lists/list-one.xml"
            ),
        },
        "currencies": currencies
        if currencies is not None
        else {
            "USD": {"minor_units": 2},
            "JPY": {"minor_units": 0},
            "KWD": {"minor_units": 3},
        },
    }


def override_document(currencies: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": "test override",
        "currencies": currencies,
    }


class TestBundledCurrencyRegistry:
    def test_default_registry_contains_pinned_iso_currencies(self) -> None:
        assert len(DEFAULT_CURRENCY_REGISTRY.entries) == 155
        assert DEFAULT_CURRENCY_REGISTRY.get("USD") == 2
        assert DEFAULT_CURRENCY_REGISTRY.get("JPY") == 0
        assert DEFAULT_CURRENCY_REGISTRY.get("KWD") == 3

    def test_default_registry_has_only_valid_codes_and_exponents(self) -> None:
        for code, minor_units in DEFAULT_CURRENCY_REGISTRY.entries.items():
            assert len(code) == 3
            assert code.isascii()
            assert code.isalpha()
            assert code == code.upper()
            assert type(minor_units) is int
            assert 0 <= minor_units <= 4

    def test_default_registry_excludes_fund_and_not_applicable_codes(self) -> None:
        assert "XAD" not in DEFAULT_CURRENCY_REGISTRY.entries
        assert "BOV" not in DEFAULT_CURRENCY_REGISTRY.entries
        assert "XAU" not in DEFAULT_CURRENCY_REGISTRY.entries

    def test_entries_are_immutable(self) -> None:
        with pytest.raises(TypeError):
            DEFAULT_CURRENCY_REGISTRY.entries["USD"] = 3  # type: ignore[index]

    def test_default_registry_is_a_single_module_snapshot(self) -> None:
        assert load_default_currency_registry().entries == DEFAULT_CURRENCY_REGISTRY.entries


class TestCurrencyCodeNormalization:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("USD", "USD"),
            ("usd", "USD"),
            ("  usd  ", "USD"),
            ("jPy", "JPY"),
        ],
    )
    def test_normalize_code(self, value: str, expected: str) -> None:
        assert DEFAULT_CURRENCY_REGISTRY.normalize_code(value) == expected
        assert normalize_currency_code(value) == expected

    @pytest.mark.parametrize(
        "value",
        [None, "", "US", "USDD", "US1", "U S", "ＵＳＤ", "ſsd", 840],
    )
    def test_rejects_malformed_codes(self, value: object) -> None:
        with pytest.raises(InvalidCurrencyError):
            DEFAULT_CURRENCY_REGISTRY.normalize_code(value)  # type: ignore[arg-type]

    def test_rejects_well_formed_but_unsupported_code(self) -> None:
        with pytest.raises(UnsupportedCurrencyError, match="ZZZ"):
            DEFAULT_CURRENCY_REGISTRY.get("zzz")


class TestCurrencyPrecisionOverrides:
    def test_overlay_overrides_and_extends_baseline(self) -> None:
        registry = CurrencyPrecisionRegistry(
            bundled_json=baseline_document(),
            override_json=override_document(
                {
                    "USD": {"minor_units": 3},
                    "XTS": {"minor_units": 2},
                }
            ),
        )

        assert registry.get("USD") == 3
        assert registry.get("XTS") == 2
        assert registry.get("JPY") == 0
        assert dict(registry.overridden_codes) == {"USD": (2, 3)}
        assert dict(registry.added_codes) == {"XTS": 2}

    def test_changed_iso_precision_is_reported(self, caplog: pytest.LogCaptureFixture) -> None:
        with caplog.at_level(logging.WARNING, logger="bondforge.currencies.registry"):
            CurrencyPrecisionRegistry(
                bundled_json=baseline_document(),
                override_json=override_document({"USD": {"minor_units": 3}}),
            )

        assert "changes ISO baseline for USD: 2 -> 3" in caplog.text

    def test_same_iso_precision_is_not_reported_as_a_change(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        with caplog.at_level(logging.WARNING, logger="bondforge.currencies.registry"):
            registry = CurrencyPrecisionRegistry(
                bundled_json=baseline_document(),
                override_json=override_document({"USD": {"minor_units": 2}}),
            )

        assert not registry.overridden_codes
        assert "changes ISO baseline" not in caplog.text

    def test_override_metadata_is_immutable(self) -> None:
        registry = CurrencyPrecisionRegistry(
            bundled_json=baseline_document(),
            override_json=override_document({"XTS": {"minor_units": 2}}),
        )
        with pytest.raises(TypeError):
            registry.added_codes["ABC"] = 2  # type: ignore[index]


class TestCurrencyDocumentValidation:
    @pytest.mark.parametrize("minor_units", [-1, 5, 2.0, "2", True, None])
    def test_rejects_invalid_minor_unit_values(self, minor_units: object) -> None:
        with pytest.raises(CurrencyPrecisionConfigError):
            CurrencyPrecisionRegistry(
                bundled_json=baseline_document(),
                override_json=override_document(
                    {"XTS": {"minor_units": minor_units}}
                ),
            )

    @pytest.mark.parametrize("code", ["usd", "US", "US1", "ＵＳＤ", " XTS"])
    def test_rejects_invalid_override_codes(self, code: str) -> None:
        with pytest.raises(CurrencyPrecisionConfigError):
            CurrencyPrecisionRegistry(
                bundled_json=baseline_document(),
                override_json=override_document({code: {"minor_units": 2}}),
            )

    def test_rejects_invalid_schema_version(self) -> None:
        document = baseline_document()
        document["schema_version"] = True
        with pytest.raises(CurrencyPrecisionConfigError):
            CurrencyPrecisionRegistry(bundled_json=document)

    def test_rejects_missing_source_provenance(self) -> None:
        document = baseline_document()
        document["source"] = {"standard": "ISO 4217"}
        with pytest.raises(CurrencyPrecisionConfigError):
            CurrencyPrecisionRegistry(bundled_json=document)

    def test_rejects_empty_currency_map(self) -> None:
        with pytest.raises(CurrencyPrecisionConfigError):
            CurrencyPrecisionRegistry(bundled_json=baseline_document({}))

    def test_rejects_extra_entry_fields(self) -> None:
        with pytest.raises(CurrencyPrecisionConfigError):
            CurrencyPrecisionRegistry(
                bundled_json=baseline_document(),
                override_json=override_document(
                    {"XTS": {"minor_units": 2, "description": "test"}}
                ),
            )


class TestOverrideFileLoading:
    def test_loads_absolute_override_path(self, tmp_path: Path) -> None:
        override_path = tmp_path / "currency-override.json"
        override_path.write_text(
            json.dumps(override_document({"USD": {"minor_units": 3}})),
            encoding="utf-8",
        )

        registry = load_default_currency_registry(override_path=override_path)
        assert registry.get("USD") == 3
        assert registry.get("JPY") == 0

    def test_environment_variable_selects_override(self, tmp_path: Path, monkeypatch: Any) -> None:
        override_path = tmp_path / "currency-override.json"
        override_path.write_text(
            json.dumps(override_document({"XTS": {"minor_units": 2}})),
            encoding="utf-8",
        )
        monkeypatch.setenv("BONDFORGE_CURRENCY_PRECISION_CONFIG", str(override_path))

        registry = load_default_currency_registry()
        assert registry.get("XTS") == 2

    def test_empty_environment_path_fails_closed(self, monkeypatch: Any) -> None:
        monkeypatch.setenv("BONDFORGE_CURRENCY_PRECISION_CONFIG", "  ")
        with pytest.raises(CurrencyPrecisionConfigError, match="path is empty"):
            load_default_currency_registry()

    def test_relative_override_path_is_rejected(self) -> None:
        with pytest.raises(CurrencyPrecisionConfigError, match="absolute"):
            load_default_currency_registry(override_path="relative/currency.json")

    def test_missing_override_file_fails_without_fallback(self, tmp_path: Path) -> None:
        missing_path = tmp_path / "missing.json"
        with pytest.raises(CurrencyPrecisionConfigError, match="absolute"):
            load_default_currency_registry(override_path=missing_path)

    def test_malformed_override_json_fails_without_fallback(self, tmp_path: Path) -> None:
        override_path = tmp_path / "invalid.json"
        override_path.write_text("{not-json", encoding="utf-8")
        with pytest.raises(CurrencyPrecisionConfigError, match="Unable to read"):
            load_default_currency_registry(override_path=override_path)

    def test_invalid_override_schema_fails_without_fallback(self, tmp_path: Path) -> None:
        override_path = tmp_path / "invalid-schema.json"
        override_path.write_text(
            json.dumps({"schema_version": 1, "source": "bad", "currencies": {"USD": {}}}),
            encoding="utf-8",
        )
        with pytest.raises(CurrencyPrecisionConfigError):
            load_default_currency_registry(override_path=override_path)


class TestMonetaryRounding:
    @pytest.mark.parametrize(
        ("amount", "currency", "expected"),
        [
            ("123.456", "USD", "123.46"),
            ("123.456", "JPY", "123"),
            ("123.4567", "KWD", "123.457"),
            ("-1.235", "USD", "-1.24"),
            ("1.005", "USD", "1.01"),
            ("-1.005", "USD", "-1.01"),
        ],
    )
    def test_round_half_up(
        self, amount: str, currency: str, expected: str
    ) -> None:
        assert round_monetary(Decimal(amount), currency) == Decimal(expected)

    def test_uses_injected_registry(self) -> None:
        registry = CurrencyPrecisionRegistry(
            bundled_json=baseline_document(),
            override_json=override_document({"USD": {"minor_units": 3}}),
        )
        assert round_monetary(Decimal("1.2345"), "USD", registry) == Decimal("1.235")

    @pytest.mark.parametrize("amount", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
    def test_rejects_non_finite_amounts(self, amount: Decimal) -> None:
        with pytest.raises(ValueError, match="finite"):
            round_monetary(amount, "USD")

    def test_rejects_non_decimal_amount(self) -> None:
        with pytest.raises(TypeError, match="Decimal"):
            round_monetary(1.25, "USD")  # type: ignore[arg-type]
