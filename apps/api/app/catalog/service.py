import logging
from uuid import UUID

import uuid_utils
from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog import images
from app.catalog.models import Category, Product, ProductImage, ProductStatus
from app.catalog.schemas import (
    CategoryIn,
    CategoryPatch,
    ProductIn,
    ProductPatch,
    UploadIn,
)
from app.core.errors import AppError, ErrorCode
from app.infra import s3

log = logging.getLogger(__name__)

_UNIQUE_VIOLATION = "23505"
_FOREIGN_KEY_VIOLATION = "23503"


def _new_id() -> UUID:
    return UUID(str(uuid_utils.uuid7()))


def _sqlstate(exc: IntegrityError) -> str | None:
    return getattr(exc.orig, "sqlstate", None)


def _slug_taken() -> AppError:
    return AppError(409, ErrorCode.SLUG_TAKEN, "slug already in use")


def _not_found(what: str) -> AppError:
    return AppError(404, ErrorCode.NOT_FOUND, f"{what} not found")


async def _commit_unique(session: AsyncSession) -> None:
    """Commit, turning a unique violation into SLUG_TAKEN. The UNIQUE constraint is the
    source of truth, so concurrent requests with one slug cannot both succeed."""
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if _sqlstate(exc) == _UNIQUE_VIOLATION:
            raise _slug_taken() from exc
        raise


# --- categories ----------------------------------------------------------------


async def list_categories(session: AsyncSession) -> list[Category]:
    rows = await session.scalars(select(Category).order_by(Category.position, Category.name))
    return list(rows)


async def _check_parent(session: AsyncSession, category_id: UUID | None, parent_id: UUID) -> None:
    """The parent must exist and must not be the category itself or one of its descendants."""
    cursor: UUID | None = parent_id
    while cursor is not None:
        if cursor == category_id:
            raise AppError(422, ErrorCode.INVALID_REFERENCE, "category cannot be its own ancestor")
        row = await session.get(Category, cursor)
        if row is None:
            raise AppError(422, ErrorCode.INVALID_REFERENCE, "parent category not found")
        cursor = row.parent_id


async def create_category(session: AsyncSession, data: CategoryIn) -> Category:
    if data.parent_id is not None:
        await _check_parent(session, None, data.parent_id)
    category = Category(id=_new_id(), **data.model_dump())
    session.add(category)
    await _commit_unique(session)
    return category


async def _get_category(session: AsyncSession, category_id: UUID) -> Category:
    category = await session.get(Category, category_id)
    if category is None:
        raise _not_found("category")
    return category


async def update_category(
    session: AsyncSession, category_id: UUID, data: CategoryPatch
) -> Category:
    category = await _get_category(session, category_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("parent_id") is not None:
        await _check_parent(session, category_id, changes["parent_id"])
    for field, value in changes.items():
        setattr(category, field, value)
    await _commit_unique(session)
    return category


async def delete_category(session: AsyncSession, category_id: UUID) -> None:
    category = await _get_category(session, category_id)
    await session.delete(category)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if _sqlstate(exc) == _FOREIGN_KEY_VIOLATION:
            raise AppError(
                409, ErrorCode.CATEGORY_IN_USE, "category has products or subcategories"
            ) from exc
        raise


# --- products ------------------------------------------------------------------


async def list_products(session: AsyncSession) -> list[Product]:
    rows = await session.scalars(
        select(Product).order_by(Product.created_at.desc(), Product.id.desc())
    )
    return list(rows)


async def get_product(session: AsyncSession, product_id: UUID, *, lock: bool = False) -> Product:
    stmt = select(Product).where(Product.id == product_id)
    if lock:
        stmt = stmt.with_for_update(of=Product)
    product = await session.scalar(stmt)
    if product is None:
        raise _not_found("product")
    return product


async def get_active_by_slug(session: AsyncSession, slug: str) -> Product:
    product = await session.scalar(
        select(Product).where(Product.slug == slug, Product.status == ProductStatus.ACTIVE)
    )
    if product is None:
        raise _not_found("product")
    return product


async def _require_category(session: AsyncSession, category_id: UUID) -> Category:
    category = await session.get(Category, category_id)
    if category is None:
        raise AppError(422, ErrorCode.INVALID_REFERENCE, "category not found")
    return category


async def create_product(session: AsyncSession, data: ProductIn) -> Product:
    category = await _require_category(session, data.category_id)
    # Relationships are set up front: an async session cannot lazy-load them later.
    product = Product(id=_new_id(), **data.model_dump(), category=category, images=[])
    session.add(product)
    await _commit_unique(session)
    return product


async def update_product(session: AsyncSession, product_id: UUID, data: ProductPatch) -> Product:
    product = await get_product(session, product_id)
    changes = data.model_dump(exclude_unset=True)
    if "category_id" in changes:
        product.category = await _require_category(session, changes.pop("category_id"))
    for field, value in changes.items():
        setattr(product, field, value)
    await _commit_unique(session)
    return product


# --- images --------------------------------------------------------------------


async def issue_upload(
    session: AsyncSession, product_id: UUID, data: UploadIn
) -> tuple[UUID, str, dict[str, str]]:
    await get_product(session, product_id)
    upload_id = _new_id()
    url, fields = await s3.presign_post(
        images.tmp_key(product_id, upload_id), data.content_type, images.MAX_IMAGE_BYTES
    )
    return upload_id, url, fields


def _upload_invalid(reason: str) -> AppError:
    return AppError(422, ErrorCode.UPLOAD_INVALID, reason)


async def confirm_image(session: AsyncSession, product_id: UUID, upload_id: UUID) -> ProductImage:
    # The row lock serializes confirms and deletes per product, so positions cannot collide.
    await get_product(session, product_id, lock=True)
    key = images.final_key(product_id, upload_id)
    existing = await session.scalar(select(ProductImage).where(ProductImage.object_key == key))
    if existing is not None:
        return existing  # idempotent: the same upload_id always maps to the same image

    tmp = images.tmp_key(product_id, upload_id)
    try:
        content_type, size = await s3.head_object(tmp)
    except s3.ObjectMissing as exc:
        raise _upload_invalid("no uploaded file for this upload_id") from exc
    if content_type not in images.ALLOWED_TYPES:
        raise _upload_invalid("unsupported content type")
    if not 0 < size <= images.MAX_IMAGE_BYTES:
        raise _upload_invalid("file size out of range")

    await s3.copy_object(tmp, key)
    next_position = await session.scalar(
        select(func.coalesce(func.max(ProductImage.position), -1) + 1).where(
            ProductImage.product_id == product_id
        )
    )
    image = ProductImage(
        id=_new_id(),
        product_id=product_id,
        object_key=key,
        position=next_position,
        content_type=content_type,
        size_bytes=size,
    )
    session.add(image)
    await session.commit()
    await _delete_quietly(tmp)
    return image


async def delete_image(session: AsyncSession, product_id: UUID, image_id: UUID) -> None:
    await get_product(session, product_id, lock=True)
    image = await session.get(ProductImage, image_id)
    if image is None or image.product_id != product_id:
        raise _not_found("image")
    key = image.object_key
    await session.delete(image)
    await session.commit()
    await _delete_quietly(key)


async def _delete_quietly(key: str) -> None:
    # The row is the source of truth. A leftover object is invisible and, under tmp/, expires.
    try:
        await s3.delete_object(key)
    except (ClientError, BotoCoreError):
        log.warning("could not delete s3 object %s", key, exc_info=True)
