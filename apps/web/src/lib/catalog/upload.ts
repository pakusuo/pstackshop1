import { api } from "@/lib/api/client";

import type { ProductImage, Upload } from "./types";

// Presign -> POST straight to MinIO -> confirm. The browser sends the file
// cross-origin without credentials; the api never touches the bytes.
export async function uploadProductImage(productId: string, file: File): Promise<ProductImage> {
  const base = `/admin/products/${productId}/images`;
  const upload = await api<Upload>(`${base}/uploads`, {
    method: "POST",
    body: { content_type: file.type, size: file.size },
  });

  const form = new FormData();
  for (const [name, value] of Object.entries(upload.fields)) form.append(name, value);
  // S3 ignores every form field after `file`, so it must come last.
  form.append("file", file);
  const res = await fetch(upload.url, { method: "POST", body: form, credentials: "omit" });
  if (!res.ok) throw new Error(`이미지 저장소 업로드에 실패했습니다. (${res.status})`);

  return api<ProductImage>(base, { method: "POST", body: { upload_id: upload.upload_id } });
}
