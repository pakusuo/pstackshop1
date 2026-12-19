import { ApiError } from "@/lib/api/client";

const MESSAGES: Record<string, string> = {
  SLUG_TAKEN: "이미 사용 중인 슬러그입니다.",
  CATEGORY_IN_USE: "상품 또는 하위 카테고리가 있어 삭제할 수 없습니다.",
  UPLOAD_INVALID: "업로드한 이미지를 확인할 수 없습니다. 형식과 크기를 확인하세요.",
  FORBIDDEN: "권한이 없습니다.",
};

export function catalogErrorMessage(err: unknown): string {
  if (err instanceof ApiError) return MESSAGES[err.code] ?? err.message;
  return err instanceof Error ? err.message : "요청에 실패했습니다.";
}
