"""Product image rules and S3 keys. The single registry of what may be uploaded."""

from typing import Literal, get_args
from uuid import UUID

from app.settings import settings

ImageType = Literal["image/jpeg", "image/png", "image/webp"]
ALLOWED_TYPES: frozenset[str] = frozenset(get_args(ImageType))
MAX_IMAGE_BYTES = 10 * 1024 * 1024

TMP_PREFIX = "tmp/"
PUBLIC_PREFIX = "products/"


def tmp_key(product_id: UUID, upload_id: UUID) -> str:
    # Bound to one product, so an upload_id cannot be confirmed against another.
    return f"{TMP_PREFIX}{product_id}/{upload_id}"


def final_key(product_id: UUID, upload_id: UUID) -> str:
    return f"{PUBLIC_PREFIX}{product_id}/{upload_id}"


def public_url(object_key: str) -> str:
    return f"{settings.s3_public_url}/{settings.s3_bucket}/{object_key}"
