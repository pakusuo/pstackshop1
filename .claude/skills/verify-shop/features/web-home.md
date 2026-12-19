# Web home

The `/` page renders a single shadcn `Button` labeled `Hello`. It proves Next.js, Tailwind and shadcn/ui are wired together in the production build.

## Sub-features

- `home-render` returns 200 and shows the `Hello` button.

## How to get to it (user POV)

- Open `http://localhost:3000/` in a browser.

## Driving it with Playwright

Preconditions:

- The web service is `running`, and `curl -s -o /dev/null -w '%{http_code}' localhost:3000/` prints `200`.

- **Open page.** `page.goto("/")` returns status 200.
- **See button.** `page.getByRole("button", { name: "Hello" })` is visible.
- **Proof.** Run `cd apps/web && PW_OUTPUT_DIR=<evidence>/playwright npx playwright test`. The output ends with `1 passed`, and `home.png` exists under the output dir.

## Gotchas

- The compose web is a standalone production build. Code changes need `docker compose up -d --build web` before the E2E sees them.
- Run `npx playwright install chromium` once per machine, or the test fails with a missing-executable error.
