from __future__ import annotations

from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.entities import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserPublic
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


def _to_auth_response(user: User) -> AuthResponse:
    token = create_access_token(user_id=str(user.id), role=user.role, email=user.email)
    return AuthResponse(
        token=token,
        user=UserPublic(
            id=str(user.id),
            email=user.email,
            name=user.name,
            role=user.role,
        ),
    )


async def signup_user(db: AsyncSession, payload: SignupRequest) -> AuthResponse:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise ConflictError("An account with this email already exists", code="EMAIL_EXISTS")

    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role="fan",  # Server-enforced; never trust client role
        is_active=True,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "An account with this email already exists", code="EMAIL_EXISTS"
        ) from exc
    await db.refresh(user)
    return _to_auth_response(user)


async def login_user(db: AsyncSession, payload: LoginRequest) -> AuthResponse:
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise ForbiddenError("Account is inactive", code="ACCOUNT_INACTIVE")
    return _to_auth_response(user)
