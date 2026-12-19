from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.auth.models import Role

# Kept in step with apps/web/src/lib/auth/schemas.ts. The server is the authority.
Password = Annotated[str, Field(min_length=8, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: Password
    name: Name


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    # No length rule on login beyond a sane cap: old passwords must keep working.
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserOut(BaseModel):
    id: UUID
    email: str
    name: str
    role: Role
