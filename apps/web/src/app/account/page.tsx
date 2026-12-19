"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api/client";
import type { User } from "@/lib/auth/schemas";

export default function AccountPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api<User>("/auth/me")
      .then((u) => {
        if (active) setUser(u);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) router.replace("/login");
        else setError("계정 정보를 불러오지 못했습니다.");
      });
    return () => {
      active = false;
    };
  }, [router]);

  async function logout() {
    await api<void>("/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <main className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center gap-6 p-6">
      <h1 className="text-2xl font-semibold">내 계정</h1>
      {error ? <p role="alert">{error}</p> : null}
      {user ? (
        <>
          <p>
            <span className="font-medium">{user.name}</span> ({user.email})
          </p>
          <Button variant="outline" onClick={logout}>
            로그아웃
          </Button>
        </>
      ) : null}
    </main>
  );
}
