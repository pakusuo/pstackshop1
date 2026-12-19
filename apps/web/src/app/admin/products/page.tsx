"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useApiData } from "@/lib/api/use-api-data";
import { formatKrw } from "@/lib/catalog/format";
import { type AdminProduct, PRODUCT_STATUS_LABEL } from "@/lib/catalog/types";

export default function AdminProductsPage() {
  const { data: products, error } = useApiData<AdminProduct[]>("/admin/products");

  return (
    <main className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">상품</h1>
        <Link href="/admin/products/new" className={buttonVariants()}>
          새 상품
        </Link>
      </div>
      {error ? <p role="alert">상품을 불러오지 못했습니다.</p> : null}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>이름</TableHead>
            <TableHead>가격</TableHead>
            <TableHead>재고</TableHead>
            <TableHead>상태</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {products?.map((product) => (
            <TableRow key={product.id}>
              <TableCell>
                <Link href={`/admin/products/${product.id}`} className="underline">
                  {product.name}
                </Link>
              </TableCell>
              <TableCell>{formatKrw(product.price)}</TableCell>
              <TableCell>{product.stock}</TableCell>
              <TableCell>
                <Badge variant={product.status === "ACTIVE" ? "default" : "secondary"}>
                  {PRODUCT_STATUS_LABEL[product.status]}
                </Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </main>
  );
}
