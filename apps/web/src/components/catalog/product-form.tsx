"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Field, FieldShell } from "@/components/field";
import { Button } from "@/components/ui/button";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api/client";
import { catalogErrorMessage } from "@/lib/catalog/errors";
import { type ProductInput, productSchema } from "@/lib/catalog/schemas";
import {
  type AdminProduct,
  type Category,
  PRODUCT_STATUSES,
  PRODUCT_STATUS_LABEL,
} from "@/lib/catalog/types";

const EMPTY: ProductInput = {
  category_id: "",
  slug: "",
  name: "",
  description: "",
  price: 0,
  stock: 0,
  status: "DRAFT",
};

// Creates when `product` is absent, otherwise patches it.
export function ProductForm({
  categories,
  product,
  onSaved,
}: {
  categories: Category[];
  product?: AdminProduct;
  onSaved: (saved: AdminProduct) => void;
}) {
  const [saved, setSaved] = useState(false);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ProductInput>({
    resolver: zodResolver(productSchema),
    defaultValues: product ?? EMPTY,
  });

  async function onSubmit(values: ProductInput) {
    setSaved(false);
    try {
      const result = await api<AdminProduct>(
        product ? `/admin/products/${product.id}` : "/admin/products",
        { method: product ? "PATCH" : "POST", body: values },
      );
      setSaved(true);
      onSaved(result);
    } catch (err) {
      setError("root", { message: catalogErrorMessage(err) });
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex max-w-xl flex-col gap-4">
      <FieldShell id="category_id" label="카테고리" error={errors.category_id?.message}>
        <NativeSelect
          id="category_id"
          aria-invalid={errors.category_id ? true : undefined}
          {...register("category_id")}
        >
          <NativeSelectOption value="">선택하세요</NativeSelectOption>
          {categories.map((c) => (
            <NativeSelectOption key={c.id} value={c.id}>
              {c.name}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      </FieldShell>
      <Field id="slug" label="슬러그" error={errors.slug?.message} {...register("slug")} />
      <Field id="name" label="이름" error={errors.name?.message} {...register("name")} />
      <FieldShell id="description" label="설명" error={errors.description?.message}>
        <Textarea id="description" rows={4} {...register("description")} />
      </FieldShell>
      <Field
        id="price"
        label="가격"
        type="number"
        min={0}
        error={errors.price?.message}
        {...register("price", { valueAsNumber: true })}
      />
      <Field
        id="stock"
        label="재고"
        type="number"
        min={0}
        error={errors.stock?.message}
        {...register("stock", { valueAsNumber: true })}
      />
      <FieldShell id="status" label="상태" error={errors.status?.message}>
        <NativeSelect id="status" {...register("status")}>
          {PRODUCT_STATUSES.map((status) => (
            <NativeSelectOption key={status} value={status}>
              {PRODUCT_STATUS_LABEL[status]}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      </FieldShell>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      ) : null}
      {saved ? <p role="status" className="text-sm">저장되었습니다.</p> : null}
      <Button type="submit" disabled={isSubmitting}>
        저장
      </Button>
    </form>
  );
}
