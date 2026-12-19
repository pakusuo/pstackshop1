import Image from "next/image";

import type { ProductImage } from "@/lib/catalog/types";

// Served straight from MinIO on another origin, so the Next optimizer (which
// runs inside the web container and cannot reach localhost:9000) is skipped.
export function ProductImageView({ image, alt }: { image: ProductImage; alt: string }) {
  return (
    <Image
      src={image.url}
      alt={alt}
      width={320}
      height={320}
      unoptimized
      className="aspect-square rounded-lg object-cover"
    />
  );
}
