import { execFileSync } from "node:child_process";
import path from "node:path";

import { expect, test } from "@playwright/test";

const REPO_ROOT = path.resolve(__dirname, "../../..");

// 1x1 red PNG.
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg==",
  "base64",
);

test("admin creates a product, uploads an image, and the product page shows it", async ({
  page,
  baseURL,
}, testInfo) => {
  const run = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const email = `admin-${run}@example.com`;
  const password = "correct-horse-battery";
  const categorySlug = `cat-${run}`;
  const categoryName = `카테고리 ${run}`;
  const productSlug = `prod-${run}`;
  const productName = `상품 ${run}`;

  const registered = await page.request.post("/api/auth/register", {
    headers: { Origin: new URL(baseURL!).origin },
    data: { email, password, name: "E2E 관리자" },
  });
  expect(registered.ok()).toBe(true);
  execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.cli", "promote-admin", email], {
    cwd: REPO_ROOT,
  });

  await page.goto("/login");
  await page.getByLabel("이메일").fill(email);
  await page.getByLabel("비밀번호").fill(password);
  await page.getByRole("button", { name: "로그인" }).click();
  await expect(page).toHaveURL(/\/account$/);

  await page.goto("/admin/categories");
  await page.getByLabel("슬러그", { exact: true }).fill(categorySlug);
  await page.getByLabel("이름", { exact: true }).fill(categoryName);
  await page.getByRole("button", { name: "추가" }).click();
  await expect(page.getByRole("cell", { name: categoryName })).toBeVisible();

  await page.goto("/admin/products/new");
  await page.getByLabel("카테고리").selectOption({ label: categoryName });
  await page.getByLabel("슬러그", { exact: true }).fill(productSlug);
  await page.getByLabel("이름", { exact: true }).fill(productName);
  await page.getByLabel("설명").fill("E2E 설명");
  await page.getByLabel("가격").fill("12000");
  await page.getByLabel("재고").fill("5");
  await page.getByLabel("상태").selectOption({ label: "판매중" });
  await page.getByRole("button", { name: "저장" }).click();
  await expect(page).toHaveURL(/\/admin\/products\/[0-9a-f-]{36}$/);

  await page.getByLabel("이미지 파일").setInputFiles({
    name: "pixel.png",
    mimeType: "image/png",
    buffer: PNG,
  });
  await page.getByRole("button", { name: "업로드" }).click();
  await expect(page.getByRole("img", { name: productName })).toBeVisible();

  await page.getByRole("link", { name: "상품 페이지 보기" }).click();
  await expect(page).toHaveURL(new RegExp(`/products/${productSlug}$`));
  await expect(page.getByRole("heading", { level: 1, name: productName })).toBeVisible();
  await expect(page.getByText("₩12,000")).toBeVisible();

  const image = page.getByRole("img", { name: productName });
  await expect(image).toBeVisible();
  await expect.poll(() => image.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBeGreaterThan(0);
  await page.screenshot({ path: testInfo.outputPath("product.png"), fullPage: true });
});
