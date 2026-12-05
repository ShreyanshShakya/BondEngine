"""Domain exceptions for the market-data and curve engine."""

from __future__ import annotations

from dataclasses import dataclass

from ..exceptions import BondForgeError


class CurveError(BondForgeError):
    """Base class for market-data curve errors."""


class CurveNotFoundError(CurveError):
    """Raised when a curve identifier is not registered."""


class ExtrapolationError(CurveError):
    """Raised when a discount factor is requested beyond the last market pillar."""


class InterpolationError(CurveError):
    """Raised when interpolation cannot produce a valid discount factor."""


@dataclass(frozen=True, slots=True)
class CurveValidationIssue:
    """One machine-readable curve validation issue."""

    code: str
    message: str


class CurveValidationError(CurveError, ValueError):
    """Raised when curve inputs fail structural or financial validation."""

    def __init__(self, issues: tuple[CurveValidationIssue, ...]) -> None:
        self.issues = issues
        details = "; ".join(f"{issue.code}: {issue.message}" for issue in issues)
        super().__init__(details)
