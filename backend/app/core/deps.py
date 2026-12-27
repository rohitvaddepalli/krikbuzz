from __future__ import annotations

import uuid
from collections.abc import Callable

import jwt
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.entities import User
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

bearer_scheme = HTTPBearer(auto_error=False)


async def _resolve_user(
    credentials: HTTPAuthorizationCredentials | None,
    db: AsyncSession,
    required: bool,
) -> User | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        if required:
            raise UnauthorizedError("Authentication required", code="AUTH_REQUIRED")
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        if required:
            raise UnauthorizedError("Invalid or expired token", code="INVALID_TOKEN") from exc
        return None

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        if required:
            raise UnauthorizedError("User not found", code="USER_NOT_FOUND")
        return None
    if not user.is_active:
        raise ForbiddenError("Account is inactive", code="ACCOUNT_INACTIVE")
    return user


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await _resolve_user(credentials, db, required=True)
    assert user is not None
    return user


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    return await _resolve_user(credentials, db, required=False)


def require_role(required_role: str) -> Callable[..., User]:
    async def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role != required_role:
            raise ForbiddenError(
                f"Role '{required_role}' is required for this action",
                code="INSUFFICIENT_ROLE",
            )
        return current_user

    return _checker
