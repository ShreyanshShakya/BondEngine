"""ISO 4217-backed currency precision registry and monetary rounding."""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Mapping
from decimal import Decimal, ROUND_HALF_UP
from importlib.resources import files
from pathlib import Path
from types import MappingProxyType
from typing import Any

from ..exceptions import (
    CurrencyPrecisionConfigError,
    InvalidCurrencyError,
    UnsupportedCurrencyError,
)

logger = logging.getLogger(__name__)

_CURRENCY_CODE_PATTERN = re.compile(r"[A-Z]{3}", flags=re.ASCII)
_MINOR_UNITS_MIN = 0
_MINOR_UNITS_MAX = 4
_SCHEMA_VERSION = 1
_BUNDLED_RESOURCE = ("resources", "currency_precision.json")


def _require_mapping(value: object, *, description: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise CurrencyPrecisionConfigError(f"{description} must be a JSON object")
    return value


def _validate_document(
    document: object,
    *,
    description: str,
    bundled: bool,
) -> dict[str, int]:
    root = _require_mapping(document, description=description)

    version = root.get("schema_version")
    if type(version) is not int or version != _SCHEMA_VERSION:
        raise CurrencyPrecisionConfigError(
            f"{description} schema_version must be {_SCHEMA_VERSION}"
        )

    source = root.get("source")
    if bundled:
        source_object = _require_mapping(source, description=f"{description}.source")
        required_source_fields = {
            "standard",
            "maintenance_agency",
            "list",
            "source_revision_date",
            "retrieved_date",
            "source_url",
        }
        if not required_source_fields.issubset(source_object):
            missing = sorted(required_source_fields - set(source_object))
            raise CurrencyPrecisionConfigError(
                f"{description}.source is missing fields: {missing}"
            )
        for field in required_source_fields:
            field_value = source_object.get(field)
            if not isinstance(field_value, str) or not field_value.strip():
                raise CurrencyPrecisionConfigError(
                    f"{description}.source.{field} must be a non-empty string"
                )
        if source_object.get("standard") != "ISO 4217":
            raise CurrencyPrecisionConfigError(
                f"{description}.source.standard must be 'ISO 4217'"
            )
    elif not isinstance(source, str) or not source.strip():
        raise CurrencyPrecisionConfigError(
            f"{description}.source must be a non-empty string"
        )

    raw_currencies = _require_mapping(
        root.get("currencies"), description=f"{description}.currencies"
    )
    if not raw_currencies:
        raise CurrencyPrecisionConfigError(f"{description}.currencies must not be empty")

    validated: dict[str, int] = {}
    for code, raw_entry in raw_currencies.items():
        if not isinstance(code, str) or _CURRENCY_CODE_PATTERN.fullmatch(code) is None:
            raise CurrencyPrecisionConfigError(
                f"{description} contains invalid currency code: {code!r}"
            )

        entry = _require_mapping(
            raw_entry, description=f"{description}.currencies[{code}]"
        )
        if set(entry) != {"minor_units"}:
            raise CurrencyPrecisionConfigError(
                f"{description}.currencies[{code}] must contain only 'minor_units'"
            )

        minor_units = entry["minor_units"]
        if (
            type(minor_units) is not int
            or minor_units < _MINOR_UNITS_MIN
            or minor_units > _MINOR_UNITS_MAX
        ):
            raise CurrencyPrecisionConfigError(
                f"{description}.currencies[{code}].minor_units must be an integer "
                f"from {_MINOR_UNITS_MIN} through {_MINOR_UNITS_MAX}"
            )
        validated[code] = minor_units

    return validated


class CurrencyPrecisionRegistry:
    """Immutable snapshot mapping supported currency codes to minor-unit exponents."""

    __slots__ = ("_entries", "_overridden_codes", "_added_codes")

    def __init__(
        self,
        bundled_json: Mapping[str, Any],
        override_json: Mapping[str, Any] | None = None,
    ) -> None:
        baseline = _validate_document(
            bundled_json, description="Bundled currency registry", bundled=True
        )
        effective = dict(baseline)
        overridden: dict[str, tuple[int, int]] = {}
        added: dict[str, int] = {}

        if override_json is not None:
            overrides = _validate_document(
                override_json, description="Currency precision override", bundled=False
            )
            for code, minor_units in overrides.items():
                if code in baseline:
                    if baseline[code] != minor_units:
                        overridden[code] = (baseline[code], minor_units)
                else:
                    added[code] = minor_units
                effective[code] = minor_units

        self._entries = MappingProxyType(effective)
        self._overridden_codes = MappingProxyType(overridden)
        self._added_codes = MappingProxyType(added)

        for code, (baseline_units, effective_units) in overridden.items():
            logger.warning(
                "Currency precision override changes ISO baseline for %s: %d -> %d",
                code,
                baseline_units,
                effective_units,
            )
        for code, minor_units in added.items():
            logger.info(
                "Currency precision override adds configured code %s with %d minor units",
                code,
                minor_units,
            )

    @property
    def entries(self) -> Mapping[str, int]:
        """Read-only mapping of normalized currency codes to minor-unit exponents."""
        return self._entries

    @property
    def overridden_codes(self) -> Mapping[str, tuple[int, int]]:
        """Read-only mapping of ISO codes changed by an override (baseline, effective)."""
        return self._overridden_codes

    @property
    def added_codes(self) -> Mapping[str, int]:
        """Read-only mapping of explicitly configured non-baseline codes."""
        return self._added_codes

    def normalize_code(self, currency: str) -> str:
        """Trim and uppercase exactly three ASCII letters."""
        if not isinstance(currency, str):
            raise InvalidCurrencyError("Currency must be a three-letter ASCII code")
        stripped = currency.strip()
        if re.fullmatch(r"[A-Za-z]{3}", stripped, flags=re.ASCII) is None:
            raise InvalidCurrencyError("Currency must be a three-letter ASCII code")
        return stripped.upper()

    def get(self, currency: str) -> int:
        """Return the minor-unit exponent or reject an unsupported currency."""
        code = self.normalize_code(currency)
        try:
            return self._entries[code]
        except KeyError as exc:
            raise UnsupportedCurrencyError(f"Unsupported currency: {code}") from exc


def _read_json_file(path: Path, *, description: str) -> Mapping[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as stream:
            document: object = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CurrencyPrecisionConfigError(
            f"Unable to read {description}: {path}"
        ) from exc
    return _require_mapping(document, description=description)


def load_default_currency_registry(
    override_path: str | Path | None = None,
) -> CurrencyPrecisionRegistry:
    """Load the pinned package baseline and optional absolute-path JSON overlay."""
    if override_path is None and "BONDFORGE_CURRENCY_PRECISION_CONFIG" in os.environ:
        configured_path = os.environ["BONDFORGE_CURRENCY_PRECISION_CONFIG"]
        if not configured_path.strip():
            raise CurrencyPrecisionConfigError(
                "BONDFORGE_CURRENCY_PRECISION_CONFIG path is empty"
            )
        override_path = configured_path

    resource = files("bondforge").joinpath(*_BUNDLED_RESOURCE)
    try:
        bundled_document: object = json.loads(resource.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CurrencyPrecisionConfigError(
            "Unable to load bundled ISO 4217 currency precision resource"
        ) from exc

    override_document: Mapping[str, Any] | None = None
    if override_path is not None:
        path = Path(override_path).expanduser()
        if not path.is_absolute() or not path.is_file():
            raise CurrencyPrecisionConfigError(
                "Currency precision override must be an absolute, readable file"
            )
        override_document = _read_json_file(
            path, description="Currency precision override"
        )

    if not isinstance(bundled_document, Mapping):
        raise CurrencyPrecisionConfigError("Bundled currency registry must be a JSON object")

    return CurrencyPrecisionRegistry(
        bundled_json=bundled_document,
        override_json=override_document,
    )


def normalize_currency_code(value: str) -> str:
    """Normalize a code using the process-wide immutable registry snapshot."""
    return DEFAULT_CURRENCY_REGISTRY.normalize_code(value)


def round_monetary(
    amount: Decimal,
    currency: str,
    registry: CurrencyPrecisionRegistry | None = None,
) -> Decimal:
    """Round a finite Decimal using the currency's minor units and ROUND_HALF_UP."""
    if not isinstance(amount, Decimal):
        raise TypeError("Monetary amount must be a Decimal")
    if not amount.is_finite():
        raise ValueError("Monetary amount must be finite")

    active_registry = registry if registry is not None else DEFAULT_CURRENCY_REGISTRY
    places = active_registry.get(currency)
    quantizer = Decimal("1").scaleb(-places)
    return amount.quantize(quantizer, rounding=ROUND_HALF_UP)


DEFAULT_CURRENCY_REGISTRY = load_default_currency_registry()
