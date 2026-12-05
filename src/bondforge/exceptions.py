"""Shared exception hierarchy for BondForge."""


class BondForgeError(Exception):
    """Base exception for all BondForge domain errors."""


class ConfigurationError(BondForgeError):
    """Raised when configuration is invalid or cannot be loaded."""


class CurrencyPrecisionConfigError(ConfigurationError):
    """Raised when the bundled currency data or deployment override is invalid."""


class InvalidCurrencyError(BondForgeError):
    """Raised when a currency code is malformed."""


class UnsupportedCurrencyError(BondForgeError):
    """Raised when a well-formed currency code is not in the registry."""


class BondValidationError(BondForgeError):
    """Raised when bond instrument parameters fail validation."""


class CurveSettlementDateError(BondValidationError, ValueError):
    """Raised when settlement precedes the curve valuation date.

    Also subclasses ValueError for compatibility with callers that previously
    handled this specific pre-valuation condition as a ValueError.
    """


class CalculationError(BondForgeError):
    """Raised when a financial calculation fails or produces invalid results."""
