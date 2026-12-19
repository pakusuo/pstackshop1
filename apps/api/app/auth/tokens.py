"""JWT issue/decode, the Redis refresh allowlist, and the signed CSRF token.

Redis keys owned here:
  refresh:{jti}      "{user_id}:{fam}"  remaining refresh lifetime   (allowlist)
  rotated:{jti}      "1"                refresh_grace_seconds        (concurrent-refresh grace)
  revoked_fam:{fam}  "1"                refresh lifetime             (family kill switch)
"""

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any
from uuid import UUID

import jwt
from redis.asyncio import Redis

from app.auth.models import Role
from app.settings import settings

_ALG = "HS256"


@dataclass(frozen=True)
class AccessClaims:
    sub: UUID
    role: Role
    fam: str


@dataclass(frozen=True)
class RefreshClaims:
    sub: UUID
    jti: str
    fam: str
    exp: int


def new_family() -> str:
    return secrets.token_urlsafe(16)


def issue_access(sub: UUID, role: Role, fam: str) -> str:
    now = int(time.time())
    payload = {
        "sub": str(sub),
        "role": role.value,
        "fam": fam,
        "iat": now,
        "exp": now + settings.access_ttl_seconds,
    }
    return jwt.encode(payload, settings.jwt_access_secret.get_secret_value(), algorithm=_ALG)


def issue_refresh(sub: UUID, fam: str) -> tuple[str, RefreshClaims]:
    now = int(time.time())
    claims = RefreshClaims(
        sub=sub, jti=secrets.token_urlsafe(16), fam=fam, exp=now + settings.refresh_ttl_seconds
    )
    payload = {"sub": str(sub), "jti": claims.jti, "fam": fam, "iat": now, "exp": claims.exp}
    token = jwt.encode(payload, settings.jwt_refresh_secret.get_secret_value(), algorithm=_ALG)
    return token, claims


def _decode(token: str, secret: str, required: list[str], verify_exp: bool) -> dict[str, Any]:
    return jwt.decode(
        token,
        secret,
        algorithms=[_ALG],
        options={"require": required, "verify_exp": verify_exp},
    )


def decode_access(token: str | None, *, verify_exp: bool = True) -> AccessClaims | None:
    if not token:
        return None
    try:
        p = _decode(
            token,
            settings.jwt_access_secret.get_secret_value(),
            ["sub", "role", "fam", "exp", "iat"],
            verify_exp,
        )
        return AccessClaims(sub=UUID(p["sub"]), role=Role(p["role"]), fam=str(p["fam"]))
    except (jwt.PyJWTError, ValueError):
        return None


def decode_refresh(token: str | None, *, verify_exp: bool = True) -> RefreshClaims | None:
    if not token:
        return None
    try:
        p = _decode(
            token,
            settings.jwt_refresh_secret.get_secret_value(),
            ["sub", "jti", "fam", "exp", "iat"],
            verify_exp,
        )
        return RefreshClaims(
            sub=UUID(p["sub"]), jti=str(p["jti"]), fam=str(p["fam"]), exp=int(p["exp"])
        )
    except (jwt.PyJWTError, ValueError):
        return None


# --- Redis allowlist -------------------------------------------------------


def _session_value(claims: RefreshClaims) -> str:
    return f"{claims.sub}:{claims.fam}"


async def store_refresh(r: Redis, claims: RefreshClaims) -> None:
    ttl = max(claims.exp - int(time.time()), 1)
    await r.set(f"refresh:{claims.jti}", _session_value(claims), ex=ttl)


class Rotation(Enum):
    ROTATED = auto()
    """The token was live and is now consumed. Issue a new one in the same family."""
    ALREADY_ROTATED = auto()
    """A concurrent request rotated it within the grace window. Keep the cookies it set."""
    REJECTED = auto()
    """Reused, revoked or unknown. The whole family is now revoked."""


async def consume_refresh(r: Redis, claims: RefreshClaims) -> Rotation:
    if await r.exists(f"revoked_fam:{claims.fam}"):
        return Rotation.REJECTED
    value = await r.getdel(f"refresh:{claims.jti}")
    if value == _session_value(claims):
        await r.set(f"rotated:{claims.jti}", "1", ex=settings.refresh_grace_seconds)
        return Rotation.ROTATED
    if value is None and await r.exists(f"rotated:{claims.jti}"):
        return Rotation.ALREADY_ROTATED
    await revoke_family(r, claims)
    return Rotation.REJECTED


async def revoke_family(r: Redis, claims: RefreshClaims) -> None:
    async with r.pipeline(transaction=True) as pipe:
        pipe.delete(f"refresh:{claims.jti}")
        pipe.set(f"revoked_fam:{claims.fam}", "1", ex=settings.refresh_ttl_seconds)
        await pipe.execute()


# --- CSRF ------------------------------------------------------------------


def _csrf_sig(fam: str, nonce: str) -> str:
    key = settings.csrf_secret.get_secret_value().encode()
    return hmac.new(key, f"{fam}.{nonce}".encode(), hashlib.sha256).hexdigest()


def issue_csrf(fam: str) -> str:
    nonce = secrets.token_urlsafe(32)
    return f"{nonce}.{_csrf_sig(fam, nonce)}"


def csrf_matches_family(token: str, fam: str) -> bool:
    nonce, _, sig = token.partition(".")
    return bool(nonce and sig) and hmac.compare_digest(sig, _csrf_sig(fam, nonce))
