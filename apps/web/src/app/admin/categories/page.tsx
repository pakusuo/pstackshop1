"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Field } from "@/components/field";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api/client";
import { useApiData } from "@/lib/api/use-api-data";
import { catalogErrorMessage } from "@/lib/catalog/errors";
import { type CategoryInput, categorySchema } from "@/lib/catalog/schemas";
import type { Category } from "@/lib/catalog/types";

export default function AdminCategoriesPage() {
  const { data: categories, error, reload } = useApiData<Category[]>("/admin/categories");
  const [actionError, setActionError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<CategoryInput>({ resolver: zodResolver(categorySchema) });

  async function onSubmit(values: CategoryInput) {
    try {
      await api<Category>("/admin/categories", { method: "POST", body: values });
      reset();
      setActionError(null);
      reload();
    } catch (err) {
      setError("root", { message: catalogErrorMessage(err) });
    }
  }

  async function remove(category: Category) {
    try {
      await api<void>(`/admin/categories/${category.id}`, { method: "DELETE" });
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(catalogErrorMessage(err));
    }
  }

  return (
    <main className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">카테고리</h1>

      <form
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="flex flex-col gap-4 sm:flex-row sm:items-start"
      >
        <Field id="slug" label="슬러그" error={errors.slug?.message} {...register("slug")} />
        <Field id="name" label="이름" error={errors.name?.message} {...register("name")} />
        <Button type="submit" disabled={isSubmitting} className="sm:mt-6">
          추가
        </Button>
      </form>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      ) : null}
      {actionError ? (
        <p role="alert" className="text-sm text-destructive">
          {actionError}
        </p>
      ) : null}
      {error ? <p role="alert">카테고리를 불러오지 못했습니다.</p> : null}

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>이름</TableHead>
            <TableHead>슬러그</TableHead>
            <TableHead className="w-24" />
          </TableRow>
        </TableHeader>
        <TableBody>
          {categories?.map((category) => (
            <TableRow key={category.id}>
              <TableCell>{category.name}</TableCell>
              <TableCell>{category.slug}</TableCell>
              <TableCell>
                <Button variant="outline" size="sm" onClick={() => remove(category)}>
                  삭제
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </main>
  );
}
