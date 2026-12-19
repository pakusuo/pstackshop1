from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class ErrorCode(StrEnum):
    EMAIL_TAKEN = "EMAIL_TAKEN"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    NOT_AUTHENTICATED = "NOT_AUTHENTICATED"
    CSRF_FAILED = "CSRF_FAILED"
    SESSION_STORE_UNAVAILABLE = "SESSION_STORE_UNAVAILABLE"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    SLUG_TAKEN = "SLUG_TAKEN"
    CATEGORY_IN_USE = "CATEGORY_IN_USE"
    UPLOAD_INVALID = "UPLOAD_INVALID"
    INVALID_REFERENCE = "INVALID_REFERENCE"


class ErrorOut(BaseModel):
    code: ErrorCode
    message: str
    details: dict[str, Any] | None = None


class AppError(Exception):
    def __init__(self, status: int, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message

    def to_out(self) -> ErrorOut:
        return ErrorOut(code=self.code, message=self.message)
