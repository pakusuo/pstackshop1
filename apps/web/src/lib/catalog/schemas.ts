import { z } from "zod";

import { PRODUCT_STATUSES } from "./types";

// Fast client feedback only. The api's Pydantic models are the authority.

const slug = z
  .string()
  .max(100, { error: "슬러그는 100자 이하여야 합니다." })
  .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, {
    error: "슬러그는 영소문자, 숫자, 하이픈만 사용할 수 있습니다.",
  });

export const categorySchema = z.object({
  slug,
  name: z
    .string()
    .trim()
    .min(1, { error: "이름을 입력하세요." })
    .max(50, { error: "이름은 50자 이하여야 합니다." }),
});

const wholeNumber = (label: string) =>
  z
    .number({ error: `${label}을(를) 숫자로 입력하세요.` })
    .int({ error: `${label}은(는) 정수여야 합니다.` })
    .min(0, { error: `${label}은(는) 0 이상이어야 합니다.` })
    .max(10 ** 12, { error: `${label}이(가) 너무 큽니다.` });

export const productSchema = z.object({
  category_id: z.string().min(1, { error: "카테고리를 선택하세요." }),
  slug,
  name: z
    .string()
    .trim()
    .min(1, { error: "이름을 입력하세요." })
    .max(100, { error: "이름은 100자 이하여야 합니다." }),
  description: z.string(),
  price: wholeNumber("가격"),
  stock: wholeNumber("재고"),
  status: z.enum(PRODUCT_STATUSES),
});

export type CategoryInput = z.infer<typeof categorySchema>;
export type ProductInput = z.infer<typeof productSchema>;
