"""Error model. Every failure leaves the API as {"error": {"code", "message"}, "request_id"}."""

from __future__ import annotations

# Actionable codes. Validation, authentication, authorization, conflict, dependency timeout,
# unknown remote outcome and internal failure are all distinct, as the PRD requires.
VALIDATION_FAILED = "VALIDATION_FAILED"
UNAUTHENTICATED = "UNAUTHENTICATED"
FORBIDDEN = "FORBIDDEN"
NOT_FOUND = "NOT_FOUND"
CONFLICT = "CONFLICT"
IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
PLAN_DENIED = "PLAN_DENIED"
DEPENDENCY_TIMEOUT = "DEPENDENCY_TIMEOUT"
DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
UNKNOWN_REMOTE_OUTCOME = "UNKNOWN_REMOTE_OUTCOME"
INTERNAL = "INTERNAL"


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
