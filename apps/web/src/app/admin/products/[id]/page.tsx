"use client";

import Link from "next/link";
import { use } from "react";

import { ImageManager } from "@/components/catalog/image-manager";
import { ProductForm } from "@/components/catalog/product-form";
import { useApiData } from "@/lib/api/use-api-data";
import type { AdminProduct, Category } from "@/lib/catalog/types";

export default function EditProductPage({ params }: PageProps<"/admin/products/[id]">) {
  const { id } = use(params);
  const { data: product, error, reload } = useApiData<AdminProduct>(`/admin/products/${id}`);
  const { data: categories } = useApiData<Category[]>("/admin/categories");

  return (
    <main className="flex flex-col gap-8">
      <h1 className="text-2xl font-semibold">상품 수정</h1>
      {error ? <p role="alert">상품을 불러오지 못했습니다.</p> : null}
      {product && categories ? (
        <>
          <Link href={`/products/${product.slug}`} className="text-sm underline">
            상품 페이지 보기
          </Link>
          <ProductForm categories={categories} product={product} onSaved={reload} />
          <ImageManager product={product} onChanged={reload} />
        </>
      ) : null}
    </main>
  );
}
