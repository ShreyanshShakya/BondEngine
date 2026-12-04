"""Minimal runtime configuration foundation."""

from collections.abc import Mapping
from dataclasses import dataclass

from .exceptions import ConfigurationError

_ALLOWED_ENVS = {"development", "test", "production"}
_ALLOWED_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


@dataclass(frozen=True, slots=True)
class RuntimeSettings:
    """Immutable runtime configuration."""

    environment: str = "development"
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        """Normalize and validate settings at construction time."""
        object.__setattr__(self, "environment", _validate_environment(self.environment))
        object.__setattr__(self, "log_level", _validate_log_level(self.log_level))


def _normalize_env(value: str) -> str:
    """Normalize environment value."""
    return value.strip().lower()


def _normalize_log_level(value: str) -> str:
    """Normalize log level value."""
    return value.strip().upper()


def _validate_environment(env: str) -> str:
    """Validate environment value."""
    normalized = _normalize_env(env)
    if normalized not in _ALLOWED_ENVS:
        raise ConfigurationError(f"Invalid environment: {env!r}. Allowed: {sorted(_ALLOWED_ENVS)}")
    return normalized


def _validate_log_level(level: str) -> str:
    """Validate log level value."""
    normalized = _normalize_log_level(level)
    if normalized not in _ALLOWED_LOG_LEVELS:
        raise ConfigurationError(
            f"Invalid log level: {level!r}. Allowed: {sorted(_ALLOWED_LOG_LEVELS)}"
        )
    return normalized


def load_settings(environ: Mapping[str, str] | None = None) -> RuntimeSettings:
    """
    Load runtime settings from environment or explicit mapping.

    Args:
        environ: Optional mapping of environment variables. If provided,
            this is used instead of os.environ. Useful for deterministic testing.

    Returns:
        RuntimeSettings with validated configuration.

    Raises:
        ConfigurationError: If environment or log level values are invalid.
    """
    import os

    source = environ if environ is not None else os.environ

    env_raw = source.get("BONDFORGE_ENV", "development")
    log_level_raw = source.get("BONDFORGE_LOG_LEVEL", "INFO")

    environment = _validate_environment(env_raw)
    log_level = _validate_log_level(log_level_raw)

    return RuntimeSettings(environment=environment, log_level=log_level)
