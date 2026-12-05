"""Thread-safe-in-process in-memory registry for immutable curve snapshots."""

from __future__ import annotations

from threading import RLock

from .errors import CurveNotFoundError
from .models import CurveIdentity, DiscountCurve


class CurveRegistry:
    """Store immutable curves by unique ID; persistence is deliberately out of scope."""

    def __init__(self) -> None:
        self._curves: dict[str, DiscountCurve] = {}
        self._lock = RLock()

    def add(self, curve: DiscountCurve) -> None:
        """Register a curve; duplicate IDs are rejected rather than overwritten."""
        if not isinstance(curve, DiscountCurve):
            raise TypeError("curve must be a DiscountCurve")
        with self._lock:
            if curve.identity.curve_id in self._curves:
                raise ValueError(f"Curve {curve.identity.curve_id} already exists")
            self._curves[curve.identity.curve_id] = curve

    def get(self, curve_id: str) -> DiscountCurve:
        """Retrieve a registered curve by ID."""
        with self._lock:
            try:
                return self._curves[curve_id]
            except KeyError as exc:
                raise CurveNotFoundError(f"Curve {curve_id} not found") from exc

    def remove(self, curve_id: str) -> None:
        """Remove a registered curve by ID."""
        with self._lock:
            if curve_id not in self._curves:
                raise CurveNotFoundError(f"Curve {curve_id} not found")
            del self._curves[curve_id]

    def list_curves(self) -> tuple[CurveIdentity, ...]:
        """Return an immutable snapshot of registered curve identities."""
        with self._lock:
            return tuple(curve.identity for curve in self._curves.values())
