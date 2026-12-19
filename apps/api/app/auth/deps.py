from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service, tokens
from app.auth.cookies import ACCESS_COOKIE
from app.auth.models import Role, User
from app.core.errors import AppError, ErrorCode
from app.infra.db import get_session

NOT_AUTHENTICATED = AppError(401, ErrorCode.NOT_AUTHENTICATED, "not authenticated")


def current_claims(request: Request) -> tokens.AccessClaims:
    claims = tokens.decode_access(request.cookies.get(ACCESS_COOKIE))
    if claims is None:
        raise NOT_AUTHENTICATED
    return claims


async def require_admin(
    claims: Annotated[tokens.AccessClaims, Depends(current_claims)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    # The role is read from the DB, not the JWT claim: a demotion takes effect at once
    # and a promotion needs no re-login.
    user = await service.get_user(session, claims.sub)
    if user is None:
        raise NOT_AUTHENTICATED
    if user.role != Role.ADMIN:
        raise AppError(403, ErrorCode.FORBIDDEN, "admin only")
    return user
