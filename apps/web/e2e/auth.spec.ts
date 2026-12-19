import { expect, test } from "@playwright/test";

test("signup → login → logout", async ({ page, context }, testInfo) => {
  const email = `e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
  const password = "correct-horse-battery";

  await page.goto("/signup");
  await page.getByLabel("이메일").fill(email);
  await page.getByLabel("비밀번호").fill(password);
  await page.getByLabel("이름").fill("E2E 사용자");
  await page.getByRole("button", { name: "가입하기" }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel("이메일").fill(email);
  await page.getByLabel("비밀번호").fill(password);
  await page.getByRole("button", { name: "로그인" }).click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.getByText(email)).toBeVisible();

  const cookies = Object.fromEntries((await context.cookies()).map((c) => [c.name, c]));
  expect(cookies.access_token).toMatchObject({
    httpOnly: true,
    secure: true,
    sameSite: "Lax",
    path: "/",
  });
  expect(cookies.refresh_token).toMatchObject({
    httpOnly: true,
    secure: true,
    sameSite: "Strict",
    path: "/api/auth",
  });
  expect(cookies.csrf_token).toMatchObject({ httpOnly: false, secure: true });
  await page.screenshot({ path: testInfo.outputPath("account.png"), fullPage: true });

  await page.getByRole("button", { name: "로그아웃" }).click();
  await expect(page).toHaveURL(/\/login$/);

  const names = (await context.cookies()).map((c) => c.name);
  expect(names).not.toContain("access_token");
  expect(names).not.toContain("refresh_token");
  expect((await page.request.get("/api/auth/me")).status()).toBe(401);

  await page.goto("/account");
  await expect(page).toHaveURL(/\/login$/);
});

test("login form shows the server's wrong-password error", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("이메일").fill("nobody@example.com");
  await page.getByLabel("비밀번호").fill("wrong-password");
  await page.getByRole("button", { name: "로그인" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("이메일 또는 비밀번호가 올바르지 않습니다.");
});

test("signup form validates with Zod before calling the server", async ({ page }) => {
  let posted = false;
  page.on("request", (r) => {
    if (r.url().endsWith("/api/auth/register")) posted = true;
  });
  await page.goto("/signup");
  await page.getByLabel("이메일").fill("not-an-email");
  await page.getByLabel("비밀번호").fill("short");
  await page.getByRole("button", { name: "가입하기" }).click();
  await expect(page.getByText("올바른 이메일을 입력하세요.")).toBeVisible();
  await expect(page.getByText("비밀번호는 8자 이상이어야 합니다.")).toBeVisible();
  expect(posted).toBe(false);
});
