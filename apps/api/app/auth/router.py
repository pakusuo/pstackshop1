from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service, tokens
from app.auth.cookies import (
    REFRESH_COOKIE,
    clear_session_cookies,
    set_session_cookies,
)
from app.auth.deps import NOT_AUTHENTICATED, current_claims
from app.auth.models import Role, User
from app.auth.schemas import LoginIn, RegisterIn, UserOut
from app.core.errors import AppError, ErrorCode, ErrorOut
from app.infra.db import get_session
from app.infra.redis import redis

router = APIRouter(prefix="/auth", tags=["auth"])
Session = Annotated[AsyncSession, Depends(get_session)]

_STORE_DOWN = AppError(503, ErrorCode.SESSION_STORE_UNAVAILABLE, "session store unavailable")


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, name=user.name, role=Role(user.role))


async def _start_session(response: Response, user: User, fam: str) -> None:
    refresh, claims = tokens.issue_refresh(user.id, fam)
    try:
        await tokens.store_refresh(redis, claims)
    except RedisError as exc:
        raise _STORE_DOWN from exc
    set_session_cookies(
        response,
        access=tokens.issue_access(user.id, Role(user.role), fam),
        refresh=refresh,
        csrf=tokens.issue_csrf(fam),
    )


@router.post(
    "/register",
    status_code=201,
    responses={409: {"model": ErrorOut}, 403: {"model": ErrorOut}},
)
async def register(data: RegisterIn, session: Session) -> UserOut:
    return _user_out(await service.register(session, data))


@router.post("/login", responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
async def login(data: LoginIn, response: Response, session: Session) -> UserOut:
    user = await service.authenticate(session, data)
    await _start_session(response, user, tokens.new_family())
    return _user_out(user)


@router.post(
    "/refresh",
    status_code=200,
    responses={
        204: {"description": "A concurrent request already rotated this token"},
        401: {"model": ErrorOut},
        403: {"model": ErrorOut},
        503: {"model": ErrorOut},
    },
)
async def refresh(request: Request, session: Session) -> Response:
    claims = tokens.decode_refresh(request.cookies.get(REFRESH_COOKIE))
    if claims is None:
        raise NOT_AUTHENTICATED
    try:
        outcome = await tokens.consume_refresh(redis, claims)
    except RedisError as exc:
        raise _STORE_DOWN from exc

    if outcome is tokens.Rotation.ALREADY_ROTATED:
        return Response(status_code=204)
    user = None
    if outcome is tokens.Rotation.ROTATED:
        user = await service.get_user(session, claims.sub)
    if user is None:
        response = JSONResponse(
            status_code=401, content=NOT_AUTHENTICATED.to_out().model_dump(mode="json")
        )
        clear_session_cookies(response)
        return response

    response = Response(status_code=200)
    await _start_session(response, user, claims.fam)
    return response


@router.post("/logout", status_code=204, responses={403: {"model": ErrorOut}})
async def logout(request: Request, response: Response) -> None:
    # Idempotent: clears cookies even if the session is already gone.
    claims = tokens.decode_refresh(request.cookies.get(REFRESH_COOKIE), verify_exp=False)
    if claims is not None:
        try:
            await tokens.revoke_family(redis, claims)
        except RedisError as exc:
            raise _STORE_DOWN from exc
    clear_session_cookies(response)


@router.get("/me", responses={401: {"model": ErrorOut}})
async def me(
    claims: Annotated[tokens.AccessClaims, Depends(current_claims)], session: Session
) -> UserOut:
    user = await service.get_user(session, claims.sub)
    if user is None:
        raise NOT_AUTHENTICATED
    return _user_out(user)
