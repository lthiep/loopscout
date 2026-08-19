from dataclasses import dataclass

import jwt
from fastapi import Header, HTTPException, status

from .config import get_settings


@dataclass(frozen=True)
class CurrentUser:
    id: str
    email: str | None = None


async def optional_user(
    authorization: str | None = Header(default=None),
    x_dev_user: str | None = Header(default=None),
) -> CurrentUser | None:
    settings = get_settings()
    if x_dev_user and settings.dev_auth_enabled and settings.app_env != "production":
        return CurrentUser(id="00000000-0000-0000-0000-000000000001", email="local@local.test")
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid authorization header")
    if not settings.supabase_url:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Authentication is not configured")
    token = authorization.split(" ", 1)[1]
    try:
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        key = jwt.PyJWKClient(jwks_url).get_signing_key_from_jwt(token).key
        payload = jwt.decode(
            token,
            key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
        )
        return CurrentUser(id=payload["sub"], email=payload.get("email"))
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc


async def require_user(
    authorization: str | None = Header(default=None),
    x_dev_user: str | None = Header(default=None),
) -> CurrentUser:
    user = await optional_user(authorization, x_dev_user)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue")
    return user
