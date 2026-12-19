"""CSRF protection for every state-changing request.

1. Origin check on all unsafe methods, including login and register (blocks login CSRF).
2. Signed double-submit: the X-CSRF-Token header must equal the csrf_token cookie, and
   its HMAC must bind to the session's token family. Login and register run before a
   session exists, so they get check 1 only.
"""

import hmac

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.auth.cookies import ACCESS_COOKIE, CSRF_COOKIE, CSRF_HEADER, REFRESH_COOKIE
from app.auth.tokens import csrf_matches_family, decode_access, decode_refresh
from app.core.errors import ErrorCode, ErrorOut
from app.settings import settings

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
PRE_SESSION_PATHS = frozenset({"/auth/login", "/auth/register"})


def _forbidden(message: str) -> JSONResponse:
    body = ErrorOut(code=ErrorCode.CSRF_FAILED, message=message)
    return JSONResponse(status_code=403, content=body.model_dump(mode="json"))


def _session_family(request: Request) -> str | None:
    # Expiry is not checked here: CSRF only needs the family binding. Authentication
    # is checked later by the route, so an expired access token still yields a 401.
    refresh = decode_refresh(request.cookies.get(REFRESH_COOKIE), verify_exp=False)
    if refresh is not None:
        return refresh.fam
    access = decode_access(request.cookies.get(ACCESS_COOKIE), verify_exp=False)
    return access.fam if access is not None else None


def check_csrf(request: Request) -> str | None:
    """Return why the request is rejected, or None if it passes."""
    if request.method not in UNSAFE_METHODS:
        return None

    origin = request.headers.get("origin")
    if origin is not None:
        if origin not in settings.allowed_origins:
            return "origin not allowed"
    elif request.headers.get("sec-fetch-site") != "same-origin":
        return "missing origin"

    if request.url.path in PRE_SESSION_PATHS:
        return None

    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        return "csrf token missing or mismatched"
    fam = _session_family(request)
    if fam is None or not csrf_matches_family(cookie, fam):
        return "csrf token not bound to this session"
    return None


class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        reason = check_csrf(request)
        if reason is not None:
            return _forbidden(reason)
        return await call_next(request)
