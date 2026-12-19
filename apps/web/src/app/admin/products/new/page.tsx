"use client";

import { useRouter } from "next/navigation";

import { ProductForm } from "@/components/catalog/product-form";
import { useApiData } from "@/lib/api/use-api-data";
import type { Category } from "@/lib/catalog/types";

export default function NewProductPage() {
  const router = useRouter();
  const { data: categories, error } = useApiData<Category[]>("/admin/categories");

  return (
    <main className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">새 상품</h1>
      {error ? <p role="alert">카테고리를 불러오지 못했습니다.</p> : null}
      {categories ? (
        <ProductForm
          categories={categories}
          onSaved={(product) => router.push(`/admin/products/${product.id}`)}
        />
      ) : null}
    </main>
  );
}
