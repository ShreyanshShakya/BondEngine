"""Shared exception hierarchy for BondForge."""


class BondForgeError(Exception):
    """Base exception for all BondForge domain errors."""

    pass


class ConfigurationError(BondForgeError):
    """Raised when configuration is invalid or cannot be loaded."""

    pass


class BondValidationError(BondForgeError):
    """Raised when bond instrument parameters fail validation."""

    pass


class CalculationError(BondForgeError):
    """Raised when a financial calculation fails or produces invalid results."""

    pass
