import { notFound } from "next/navigation";
import { Suspense } from "react";

import { ProductImageView } from "@/components/catalog/product-image";
import { formatKrw } from "@/lib/catalog/format";
import type { PublicProduct } from "@/lib/catalog/types";

const API_URL = process.env.API_INTERNAL_URL ?? "http://api:8000";

async function fetchProduct(slug: string): Promise<PublicProduct> {
  const res = await fetch(`${API_URL}/products/${encodeURIComponent(slug)}`);
  if (res.status === 404) notFound();
  if (!res.ok) throw new Error(`product fetch failed: ${res.status}`);
  return (await res.json()) as PublicProduct;
}

async function ProductDetail({ params }: { params: Promise<{ slug: string }> }) {
  const product = await fetchProduct((await params).slug);
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 p-6">
      <p className="text-sm text-muted-foreground">{product.category.name}</p>
      <h1 className="text-3xl font-semibold">{product.name}</h1>
      <p className="text-xl">
        {formatKrw(product.price)}
        {product.in_stock ? null : <span className="ml-2 text-sm text-destructive">품절</span>}
      </p>
      <p className="whitespace-pre-line">{product.description}</p>
      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        {product.images.map((image) => (
          <li key={image.id}>
            <ProductImageView image={image} alt={product.name} />
          </li>
        ))}
      </ul>
    </main>
  );
}

export default function ProductPage({ params }: PageProps<"/products/[slug]">) {
  return (
    <Suspense fallback={<main className="p-6">불러오는 중...</main>}>
      <ProductDetail params={params} />
    </Suspense>
  );
}
