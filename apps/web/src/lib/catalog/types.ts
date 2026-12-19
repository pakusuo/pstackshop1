// Hand-written mirror of the api's catalog schemas (apps/api/app/catalog).
// Keep in step with docs: there is no OpenAPI generator yet.

export const PRODUCT_STATUSES = ["DRAFT", "ACTIVE", "ARCHIVED"] as const;
export type ProductStatus = (typeof PRODUCT_STATUSES)[number];

export const PRODUCT_STATUS_LABEL: Record<ProductStatus, string> = {
  DRAFT: "임시저장",
  ACTIVE: "판매중",
  ARCHIVED: "보관",
};

export const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"] as const;
export type ImageType = (typeof IMAGE_TYPES)[number];
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

export type Category = {
  id: string;
  parent_id: string | null;
  slug: string;
  name: string;
  position: number;
};

export type ProductImage = {
  id: string;
  url: string;
  position: number;
  content_type: ImageType;
};

export type AdminProduct = {
  id: string;
  category_id: string;
  slug: string;
  name: string;
  description: string;
  price: number;
  stock: number;
  status: ProductStatus;
  images: ProductImage[];
  created_at: string;
  updated_at: string;
};

export type PublicProduct = {
  id: string;
  slug: string;
  name: string;
  description: string;
  price: number;
  in_stock: boolean;
  category: { slug: string; name: string };
  images: ProductImage[];
};

export type Upload = {
  upload_id: string;
  url: string;
  fields: Record<string, string>;
};
