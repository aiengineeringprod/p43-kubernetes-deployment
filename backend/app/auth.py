"""X-API-Key authentication and scope checks. Deny by default: no key or no scope means no access."""

from __future__ import annotations

import hmac

from fastapi import Request

from app import errors
from app.config import Principal
from app.errors import AppError


def authenticate(request: Request) -> Principal:
    raw = request.headers.get("x-api-key")
    if not raw:
        raise AppError(401, errors.UNAUTHENTICATED, "Missing X-API-Key header.")
    # Compare every configured key in constant time so a timing side channel does not reveal a key prefix.
    matched: Principal | None = None
    for key, principal in request.app.state.settings.auth_keys.items():
        if hmac.compare_digest(key.encode(), raw.encode()):
            matched = principal
    if matched is None:
        raise AppError(401, errors.UNAUTHENTICATED, "The X-API-Key is not recognised.")
    return matched


def require(scope: str):
    """FastAPI dependency factory: authenticate, then require one scope."""

    async def dependency(request: Request) -> Principal:
        principal = authenticate(request)
        if scope not in principal.scopes:
            raise AppError(403, errors.FORBIDDEN, f"This key lacks the {scope} scope.")
        return principal

    return dependency
