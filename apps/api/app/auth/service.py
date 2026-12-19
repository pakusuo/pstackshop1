from uuid import UUID

import uuid_utils
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import Role, User
from app.auth.schemas import LoginIn, RegisterIn
from app.core.errors import AppError, ErrorCode
from app.infra.security import hash_password, needs_rehash, verify_password


async def register(session: AsyncSession, data: RegisterIn) -> User:
    user = User(
        id=UUID(str(uuid_utils.uuid7())),
        email=str(data.email),
        password_hash=await hash_password(data.password),
        name=data.name,
        role=Role.CUSTOMER,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        # The UNIQUE(citext email) constraint is the single source of truth, so two
        # concurrent sign-ups with the same email cannot both succeed.
        await session.rollback()
        raise AppError(409, ErrorCode.EMAIL_TAKEN, "email already registered") from exc
    return user


async def authenticate(session: AsyncSession, data: LoginIn) -> User:
    user = await session.scalar(select(User).where(User.email == str(data.email)))
    ok = await verify_password(user.password_hash if user else None, data.password)
    if user is None or not ok:
        raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "invalid email or password")
    if needs_rehash(user.password_hash):
        user.password_hash = await hash_password(data.password)
        await session.commit()
    return user


async def get_user(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.get(User, user_id)
