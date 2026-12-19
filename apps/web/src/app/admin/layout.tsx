"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";

import { ApiError } from "@/lib/api/client";
import { useApiData } from "@/lib/api/use-api-data";
import type { User } from "@/lib/auth/schemas";

// UX guard only. The api enforces the admin role on every /admin route.
export default function AdminLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { data: user, error } = useApiData<User>("/auth/me");
  const unauthenticated = error instanceof ApiError && error.status === 401;

  useEffect(() => {
    if (unauthenticated) router.replace("/login");
  }, [unauthenticated, router]);

  if (error && !unauthenticated) {
    return (
      <main className="p-6">
        <p role="alert">계정 정보를 불러오지 못했습니다.</p>
      </main>
    );
  }
  if (!user) return <main className="p-6">불러오는 중...</main>;
  if (user.role !== "admin") {
    return (
      <main className="p-6">
        <p role="alert">권한이 없습니다.</p>
      </main>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 p-6">
      <nav className="flex gap-4 text-sm font-medium">
        <Link href="/admin/products">상품</Link>
        <Link href="/admin/categories">카테고리</Link>
      </nav>
      {children}
    </div>
  );
}
