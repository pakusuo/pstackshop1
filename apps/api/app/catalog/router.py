from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_admin
from app.catalog import images, service
from app.catalog.models import Product, ProductImage
from app.catalog.schemas import (
    AdminProductOut,
    CategoryIn,
    CategoryOut,
    CategoryPatch,
    CategoryRef,
    ImageConfirmIn,
    ImageOut,
    ProductIn,
    ProductOut,
    ProductPatch,
    UploadIn,
    UploadOut,
)
from app.core.errors import ErrorOut
from app.infra.db import get_session

Session = Annotated[AsyncSession, Depends(get_session)]

# The one admin guard. Every route added to this router is covered.
admin = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
    responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}},
)
public = APIRouter(tags=["catalog"])


def _image_out(image: ProductImage) -> ImageOut:
    return ImageOut(
        id=image.id,
        url=images.public_url(image.object_key),
        position=image.position,
        content_type=image.content_type,
    )


def _admin_product_out(p: Product) -> AdminProductOut:
    return AdminProductOut(
        id=p.id,
        category_id=p.category_id,
        slug=p.slug,
        name=p.name,
        description=p.description,
        price=p.price,
        stock=p.stock,
        status=p.status,
        images=[_image_out(i) for i in p.images],
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


# --- categories ----------------------------------------------------------------


@admin.get("/categories")
async def list_categories(session: Session) -> list[CategoryOut]:
    return [CategoryOut.model_validate(c) for c in await service.list_categories(session)]


@admin.post("/categories", status_code=201, responses={409: {"model": ErrorOut}})
async def create_category(data: CategoryIn, session: Session) -> CategoryOut:
    return CategoryOut.model_validate(await service.create_category(session, data))


@admin.patch(
    "/categories/{category_id}", responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}}
)
async def update_category(category_id: UUID, data: CategoryPatch, session: Session) -> CategoryOut:
    return CategoryOut.model_validate(await service.update_category(session, category_id, data))


@admin.delete(
    "/categories/{category_id}",
    status_code=204,
    responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}},
)
async def delete_category(category_id: UUID, session: Session) -> None:
    await service.delete_category(session, category_id)


# --- products ------------------------------------------------------------------


@admin.get("/products")
async def list_products(session: Session) -> list[AdminProductOut]:
    return [_admin_product_out(p) for p in await service.list_products(session)]


@admin.get("/products/{product_id}", responses={404: {"model": ErrorOut}})
async def get_product(product_id: UUID, session: Session) -> AdminProductOut:
    return _admin_product_out(await service.get_product(session, product_id))


@admin.post("/products", status_code=201, responses={409: {"model": ErrorOut}})
async def create_product(data: ProductIn, session: Session) -> AdminProductOut:
    return _admin_product_out(await service.create_product(session, data))


@admin.patch(
    "/products/{product_id}", responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}}
)
async def update_product(product_id: UUID, data: ProductPatch, session: Session) -> AdminProductOut:
    return _admin_product_out(await service.update_product(session, product_id, data))


# --- images --------------------------------------------------------------------


@admin.post(
    "/products/{product_id}/images/uploads",
    status_code=201,
    responses={404: {"model": ErrorOut}},
)
async def create_upload(product_id: UUID, data: UploadIn, session: Session) -> UploadOut:
    upload_id, url, fields = await service.issue_upload(session, product_id, data)
    return UploadOut(upload_id=upload_id, url=url, fields=fields)


@admin.post(
    "/products/{product_id}/images",
    status_code=201,
    responses={404: {"model": ErrorOut}, 422: {"model": ErrorOut}},
)
async def confirm_image(product_id: UUID, data: ImageConfirmIn, session: Session) -> ImageOut:
    return _image_out(await service.confirm_image(session, product_id, data.upload_id))


@admin.delete(
    "/products/{product_id}/images/{image_id}",
    status_code=204,
    responses={404: {"model": ErrorOut}},
)
async def delete_image(product_id: UUID, image_id: UUID, session: Session) -> Response:
    await service.delete_image(session, product_id, image_id)
    return Response(status_code=204)


# --- public --------------------------------------------------------------------


@public.get("/products/{slug}", responses={404: {"model": ErrorOut}})
async def product_detail(slug: str, session: Session) -> ProductOut:
    p = await service.get_active_by_slug(session, slug)
    return ProductOut(
        id=p.id,
        slug=p.slug,
        name=p.name,
        description=p.description,
        price=p.price,
        in_stock=p.stock > 0,
        category=CategoryRef(slug=p.category.slug, name=p.category.name),
        images=[_image_out(i) for i in p.images],
    )
