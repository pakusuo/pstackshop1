import { z } from "zod";

// Client-side checks for fast feedback only. The api's Pydantic models
// (apps/api/app/auth/schemas.py) are the authority and use the same limits.

const email = z.email({ error: "올바른 이메일을 입력하세요." });

export const signupSchema = z.object({
  email,
  password: z
    .string()
    .min(8, { error: "비밀번호는 8자 이상이어야 합니다." })
    .max(128, { error: "비밀번호는 128자 이하여야 합니다." }),
  name: z
    .string()
    .trim()
    .min(1, { error: "이름을 입력하세요." })
    .max(50, { error: "이름은 50자 이하여야 합니다." }),
});

export const loginSchema = z.object({
  email,
  password: z
    .string()
    .min(1, { error: "비밀번호를 입력하세요." })
    .max(128, { error: "비밀번호는 128자 이하여야 합니다." }),
});

export type SignupInput = z.infer<typeof signupSchema>;
export type LoginInput = z.infer<typeof loginSchema>;

export type User = {
  id: string;
  email: string;
  name: string;
  role: "customer" | "admin";
};
