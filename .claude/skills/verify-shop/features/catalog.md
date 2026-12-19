# Catalog and image upload

Admin-only category and product CRUD, product images uploaded by the browser straight to MinIO with an S3 presigned POST, and the public product page. Design: `docs/design/shop-architecture.md` sections 3 and 6.

## Path

Browser: `localhost:3000/api/<path>`, rewritten to `api:8000/<path>`. Image bytes go to `localhost:9000` (MinIO) directly, and image URLs are `http://localhost:9000/app/products/{product_id}/{upload_id}`.

Every `/admin/*` route sits behind one router-level dependency (`require_admin`). It reads the role from the DB on each request. No session cookie gives 401 `NOT_AUTHENTICATED` on GET, a logged-in customer gives 403 `FORBIDDEN`. An unsafe request with no session never reaches the guard: the CSRF middleware answers 403 `CSRF_FAILED` first.

## Making an admin

```sh
docker compose exec -T api python -m app.cli promote-admin <email>   # exit 0, idempotent; exit 1 if no such user
```

Register and log in first through `:3000/api/auth/*` (see [auth](./auth.md)). No re-login is needed after promotion.

## Recipes

Use the Python `Browser` helper in `apps/api/tests/helpers.py`, or curl with a cookie jar. The upload as the browser does it:

```sh
# 1. presign (admin session, Origin and X-CSRF-Token headers as in auth.md)
POST /api/admin/products/{id}/images/uploads  {"content_type":"image/png","size":95}
#   201 {"upload_id", "url":"http://localhost:9000/app", "fields":{key, Content-Type, policy, x-amz-*}}
# 2. straight to MinIO: every field, then the file last. No cookies.
curl -s -w '%{http_code}\n' http://localhost:9000/app -F key=... -F Content-Type=image/png ... -F file=@x.png   # 204
# 3. confirm
POST /api/admin/products/{id}/images  {"upload_id":"..."}      # 201 {id, url, position, content_type}; repeat gives the same id
# 4. public page data
GET /api/products/{slug}                                       # 200 only when ACTIVE, images[].url is fetchable with no auth
```

MinIO enforces the policy, so a file over 10 MiB answers 400 `EntityTooLarge`, a different `Content-Type` than presigned answers 403, an empty file 400. Confirm without a successful upload answers 422 `UPLOAD_INVALID`.

Inspect bucket state: `docker compose exec -T api python -c "from app.infra import s3; print(s3._internal.get_bucket_policy(Bucket='app')['Policy'])"`. Expect anonymous `s3:GetObject` on `products/*` only and a 1-day lifecycle rule on `tmp/`.

## Automated coverage

- `apps/api/tests/test_catalog.py` (real HTTP through `:3000`, plus MinIO on `:9000` and `docker compose exec` for the CLI):
  - Every `/admin` route, read from the OpenAPI route table, is hit as a customer (403), with an expired token (401) and with no session (401 on GET, 403 CSRF_FAILED otherwise). A new admin route is covered with no test edit.
  - Demotion in the DB takes effect without re-login. The CLI exits 1 for an unknown email.
  - Category CRUD, slug conflict, cycle rejection, delete in use (409). Product validation, patch, list order, DRAFT and ARCHIVED are 404 publicly.
  - Full upload: presign, POST a real PNG to MinIO, confirm, confirm again returns the same image, public detail lists it, its URL returns the same bytes, delete removes it. Oversize, wrong type and empty uploads are rejected by MinIO. An upload cannot be confirmed against another product.
- Browser E2E (admin creates a product, uploads an image, the public page shows it loaded) lives in `apps/web/e2e/` and is owned by the web side of this feature.

## Known limits

- The api checks the declared `Content-Type` and size through MinIO's policy and HEAD, not the file's magic bytes. A client can upload non-image bytes labelled `image/png`.
- Tests leave their categories and products in the database. Slugs are random, so reruns do not collide.
- Image delete removes the row first and the object best-effort. A failed object delete leaves an invisible orphan.
