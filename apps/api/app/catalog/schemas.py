from datetime import datetime
from typing import Annotated, ClassVar, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.catalog.images import MAX_IMAGE_BYTES, ImageType
from app.catalog.models import ProductStatus
from app.core.money import Won

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=100)]
CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Stock = Annotated[int, Field(ge=0, le=10**9)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Patch(Strict):
    """Every field optional. An explicit null is rejected unless the field is nullable."""

    nullable: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _no_null_for_required(self) -> Self:
        for name in self.model_fields_set - self.nullable:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


# --- categories ----------------------------------------------------------------


class CategoryIn(Strict):
    slug: Slug
    name: CategoryName
    parent_id: UUID | None = None
    position: Annotated[int, Field(ge=0, le=10**6)] = 0


class CategoryPatch(Patch):
    nullable = frozenset({"parent_id"})

    slug: Slug | None = None
    name: CategoryName | None = None
    parent_id: UUID | None = None
    position: Annotated[int, Field(ge=0, le=10**6)] | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_id: UUID | None
    slug: str
    name: str
    position: int


# --- products ------------------------------------------------------------------


class ProductIn(Strict):
    category_id: UUID
    slug: Slug
    name: ProductName
    description: Annotated[str, Field(max_length=10_000)] = ""
    price: Won
    stock: Stock
    status: ProductStatus = ProductStatus.DRAFT


class ProductPatch(Patch):
    category_id: UUID | None = None
    slug: Slug | None = None
    name: ProductName | None = None
    description: Annotated[str, Field(max_length=10_000)] | None = None
    price: Won | None = None
    stock: Stock | None = None
    status: ProductStatus | None = None


class ImageOut(BaseModel):
    id: UUID
    url: str
    position: int
    content_type: str


class AdminProductOut(BaseModel):
    id: UUID
    category_id: UUID
    slug: str
    name: str
    description: str
    price: int
    stock: int
    status: ProductStatus
    images: list[ImageOut]
    created_at: datetime
    updated_at: datetime


class CategoryRef(BaseModel):
    slug: str
    name: str


class ProductOut(BaseModel):
    id: UUID
    slug: str
    name: str
    description: str
    price: int
    in_stock: bool
    category: CategoryRef
    images: list[ImageOut]


# --- image upload --------------------------------------------------------------


class UploadIn(Strict):
    content_type: ImageType
    size: Annotated[int, Field(ge=1, le=MAX_IMAGE_BYTES)]


class UploadOut(BaseModel):
    upload_id: UUID
    url: str
    fields: dict[str, str]


class ImageConfirmIn(Strict):
    upload_id: UUID
