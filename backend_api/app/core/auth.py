import hmac
import os
from collections.abc import Callable

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def _get_role_for_key(provided_key: str) -> str | None:
    analyst_key = os.getenv("ANALYST_API_KEY", "dev-analyst-key")
    admin_key = os.getenv("ADMIN_API_KEY", "dev-admin-key")
    if admin_key and hmac.compare_digest(provided_key, admin_key):
        return "admin"
    if analyst_key and hmac.compare_digest(provided_key, analyst_key):
        return "analyst"
    return None


def require_role(*allowed_roles: str) -> Callable:
    def _dependency(api_key: str | None = Security(api_key_header)) -> str:
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing X-API-Key header",
            )
        role = _get_role_for_key(api_key)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key",
            )
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role}' is not permitted; required: {list(allowed_roles)}",
            )
        return role

    return Depends(_dependency)
