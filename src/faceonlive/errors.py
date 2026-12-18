"""Errors raised by the FaceOnLive client."""
from __future__ import annotations


class FaceOnLiveError(Exception):
    """The hub answered with an error, or the request could not be completed.

    Attributes mirror the hub's error body: ``status`` (HTTP status, 0 for transport errors), ``code``
    (for example ``invalid_request`` or ``engine_unavailable``), ``message``, ``engine`` and ``request_id``.
    """

    def __init__(self, message: str, *, status: int = 0, code: str = "error",
                 engine: str | None = None, request_id: str | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.engine = engine
        self.request_id = request_id

    def __str__(self) -> str:  # pragma: no cover - trivial
        bits = [self.code]
        if self.status:
            bits.append(str(self.status))
        if self.engine:
            bits.append(f"engine={self.engine}")
        return f"{self.message} ({', '.join(bits)})"
