"""Unit tests for exceptions."""

import pytest

from bondforge.exceptions import (
    BondForgeError,
    BondValidationError,
    CalculationError,
    ConfigurationError,
)


class TestExceptionHierarchy:
    """Tests for exception inheritance hierarchy."""

    def test_base_exception(self):
        """Test base exception can be raised and caught."""
        with pytest.raises(BondForgeError):
            raise BondForgeError("base error")

    def test_configuration_error_inherits_base(self):
        """Test ConfigurationError inherits from BondForgeError."""
        assert issubclass(ConfigurationError, BondForgeError)

    def test_bond_validation_error_inherits_base(self):
        """Test BondValidationError inherits from BondForgeError."""
        assert issubclass(BondValidationError, BondForgeError)

    def test_calculation_error_inherits_base(self):
        """Test CalculationError inherits from BondForgeError."""
        assert issubclass(CalculationError, BondForgeError)

    def test_catch_specialized_via_base(self):
        """Test catching specialized errors using base exception."""
        with pytest.raises(BondForgeError):
            raise ConfigurationError("config error")

        with pytest.raises(BondForgeError):
            raise BondValidationError("validation error")

        with pytest.raises(BondForgeError):
            raise CalculationError("calc error")

    def test_message_preservation(self):
        """Test exception messages are preserved."""
        msg = "detailed error message"
        with pytest.raises(ConfigurationError) as exc_info:
            raise ConfigurationError(msg)
        assert str(exc_info.value) == msg

    def test_exception_docs(self):
        """Test exceptions have docstrings."""
        assert ConfigurationError.__doc__ is not None
        assert BondValidationError.__doc__ is not None
        assert CalculationError.__doc__ is not None
        assert BondForgeError.__doc__ is not None
