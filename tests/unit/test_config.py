"""Unit tests for configuration."""

import pytest

from bondforge.config import RuntimeSettings, load_settings
from bondforge.exceptions import ConfigurationError


class TestRuntimeSettings:
    """Tests for RuntimeSettings dataclass."""

    def test_defaults(self):
        """Test default values."""
        settings = RuntimeSettings()
        assert settings.environment == "development"
        assert settings.log_level == "INFO"

    def test_custom_values(self):
        """Test custom values."""
        settings = RuntimeSettings(environment="production", log_level="DEBUG")
        assert settings.environment == "production"
        assert settings.log_level == "DEBUG"

    def test_immutability(self):
        """Test that settings are immutable."""
        settings = RuntimeSettings()
        with pytest.raises(AttributeError):
            settings.environment = "test"  # type: ignore[misc]

    def test_direct_construction_validates_and_normalizes(self):
        """Direct construction enforces the same settings contract as the loader."""
        settings = RuntimeSettings(environment="  TEST ", log_level=" warning ")
        assert settings.environment == "test"
        assert settings.log_level == "WARNING"

    def test_direct_construction_rejects_invalid_values(self):
        """Invalid values cannot bypass validation through direct construction."""
        with pytest.raises(ConfigurationError):
            RuntimeSettings(environment="invalid")
        with pytest.raises(ConfigurationError):
            RuntimeSettings(log_level="INVALID")


class TestLoadSettings:
    """Tests for load_settings function."""

    def test_defaults_without_env(self):
        """Test defaults when no environment variables provided."""
        settings = load_settings({})
        assert settings.environment == "development"
        assert settings.log_level == "INFO"

    def test_valid_env_override(self):
        """Test valid environment override."""
        settings = load_settings({"BONDFORGE_ENV": "production"})
        assert settings.environment == "production"

    def test_valid_log_level_override(self):
        """Test valid log level override."""
        settings = load_settings({"BONDFORGE_LOG_LEVEL": "DEBUG"})
        assert settings.log_level == "DEBUG"

    def test_case_insensitive_env(self):
        """Test environment value case normalization."""
        settings = load_settings({"BONDFORGE_ENV": "PRODUCTION"})
        assert settings.environment == "production"

    def test_whitespace_normalization_env(self):
        """Test environment value whitespace normalization."""
        settings = load_settings({"BONDFORGE_ENV": "  test  "})
        assert settings.environment == "test"

    def test_whitespace_normalization_log_level(self):
        """Test log level value whitespace normalization."""
        settings = load_settings({"BONDFORGE_LOG_LEVEL": "  warning  "})
        assert settings.log_level == "WARNING"

    def test_invalid_environment(self):
        """Test invalid environment raises ConfigurationError."""
        with pytest.raises(ConfigurationError) as exc_info:
            load_settings({"BONDFORGE_ENV": "invalid"})
        assert "Invalid environment" in str(exc_info.value)

    def test_invalid_log_level(self):
        """Test invalid log level raises ConfigurationError."""
        with pytest.raises(ConfigurationError) as exc_info:
            load_settings({"BONDFORGE_LOG_LEVEL": "INVALID"})
        assert "Invalid log level" in str(exc_info.value)

    def test_explicit_mapping_isolation(self, monkeypatch: pytest.MonkeyPatch):
        """Explicit mappings take precedence over conflicting process environment values."""
        monkeypatch.setenv("BONDFORGE_ENV", "production")
        monkeypatch.setenv("BONDFORGE_LOG_LEVEL", "DEBUG")

        settings = load_settings({"BONDFORGE_ENV": "test", "BONDFORGE_LOG_LEVEL": "ERROR"})
        assert settings.environment == "test"
        assert settings.log_level == "ERROR"
