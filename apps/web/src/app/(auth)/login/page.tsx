"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";

import { Field } from "@/components/field";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api/client";
import { type LoginInput, type User, loginSchema } from "@/lib/auth/schemas";

export default function LoginPage() {
  const router = useRouter();
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginInput>({ resolver: zodResolver(loginSchema) });

  async function onSubmit(values: LoginInput) {
    try {
      await api<User>("/auth/login", { method: "POST", body: values });
      router.push("/account");
    } catch (err) {
      const message =
        err instanceof ApiError && err.code === "INVALID_CREDENTIALS"
          ? "이메일 또는 비밀번호가 올바르지 않습니다."
          : "로그인에 실패했습니다. 잠시 후 다시 시도하세요.";
      setError("root", { message });
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center gap-6 p-6">
      <h1 className="text-2xl font-semibold">로그인</h1>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-4">
        <Field
          id="email"
          label="이메일"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register("email")}
        />
        <Field
          id="password"
          label="비밀번호"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register("password")}
        />
        {errors.root ? (
          <p role="alert" className="text-sm text-destructive">
            {errors.root.message}
          </p>
        ) : null}
        <Button type="submit" disabled={isSubmitting}>
          로그인
        </Button>
      </form>
      <p className="text-sm">
        계정이 없나요? <Link href="/signup" className="underline">회원가입</Link>
      </p>
    </main>
  );
}
