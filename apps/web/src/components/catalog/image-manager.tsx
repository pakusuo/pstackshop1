"use client";

import { useRef, useState } from "react";

import { ProductImageView } from "@/components/catalog/product-image";
import { FieldShell } from "@/components/field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api/client";
import { catalogErrorMessage } from "@/lib/catalog/errors";
import { IMAGE_TYPES, type AdminProduct } from "@/lib/catalog/types";
import { uploadProductImage } from "@/lib/catalog/upload";

export function ImageManager({
  product,
  onChanged,
}: {
  product: AdminProduct;
  onChanged: () => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      onChanged();
    } catch (err) {
      setError(catalogErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function upload() {
    const file = fileInput.current?.files?.[0];
    if (!file) {
      setError("업로드할 파일을 선택하세요.");
      return;
    }
    await run(() => uploadProductImage(product.id, file));
    if (fileInput.current) fileInput.current.value = "";
  }

  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-lg font-semibold">이미지</h2>
      <div className="flex max-w-xl items-end gap-3">
        <div className="flex-1">
          <FieldShell id="image-file" label="이미지 파일">
            <Input id="image-file" type="file" accept={IMAGE_TYPES.join(",")} ref={fileInput} />
          </FieldShell>
        </div>
        <Button type="button" onClick={upload} disabled={busy}>
          업로드
        </Button>
      </div>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        {product.images.map((image) => (
          <li key={image.id} className="flex flex-col gap-2">
            <ProductImageView image={image} alt={product.name} />
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() =>
                run(() =>
                  api<void>(`/admin/products/${product.id}/images/${image.id}`, {
                    method: "DELETE",
                  }),
                )
              }
            >
              삭제
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}
