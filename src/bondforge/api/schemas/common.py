"""Common API schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class APIError(BaseModel):
    """Base API error model."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
