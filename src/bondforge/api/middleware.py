"""Request ID middleware for request correlation."""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Module logger
logger = logging.getLogger(__name__)

# Request ID validation pattern
REQUEST_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
REQUEST_ID_HEADER = "X-Request-ID"
REQUEST_ID_STATE_KEY = "request_id"


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware to generate and propagate request correlation IDs."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Read incoming request ID
        incoming_id = request.headers.get(REQUEST_ID_HEADER)

        # Validate and normalize
        if incoming_id is not None and REQUEST_ID_PATTERN.fullmatch(incoming_id):
            request_id = incoming_id
        else:
            request_id = str(uuid4())
            if incoming_id is not None:
                if not incoming_id:
                    reason = "empty"
                elif len(incoming_id) > 64:
                    reason = "too_long"
                else:
                    reason = "invalid_characters"
                # Never log the untrusted header value.
                logger.warning(
                    "Rejected invalid X-Request-ID header",
                    extra={"request_id": request_id, "reason": reason},
                )

        # Store in request state
        request.state.request_id = request_id

        # Process request
        response = await call_next(request)

        # Add request ID to response headers
        response.headers[REQUEST_ID_HEADER] = request_id

        return response


def get_request_id(request: Request) -> str:
    """Get the request ID from request state."""
    return getattr(request.state, "request_id", "unknown")
