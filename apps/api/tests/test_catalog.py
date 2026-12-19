"""Catalog and image upload tests against the running compose stack, through :3000/api.

The upload goes to MinIO on localhost:9000 exactly as the browser does it. Admins are made
with the real CLI inside the api container, run from the repo root.
"""

import struct
import subprocess
import uuid
import zlib
from pathlib import Path

import httpx2 as httpx
import jwt
import pytest
from helpers import Browser, Cookie, login, new_email, register

from app.catalog.router import admin as catalog_admin_router
from app.main import app
from app.settings import settings

REPO_ROOT = Path(__file__).resolve().parents[3]
MAX_IMAGE_BYTES = 10 * 1024 * 1024


def tiny_png() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixel = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixel) + chunk(b"IEND", b"")
    )


def promote(email: str) -> None:
    subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "api",
            "python",
            "-m",
            "app.cli",
            "promote-admin",
            email,
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def slug() -> str:
    return f"t-{uuid.uuid4().hex[:12]}"


@pytest.fixture
def customer(logged_in: Browser) -> Browser:
    return logged_in


@pytest.fixture
def admin(browser: Browser) -> Browser:
    email = new_email()
    assert register(browser, email).status_code == 201
    assert login(browser, email).status_code == 200
    promote(email)  # after login: the role is read from the DB, so no re-login is needed
    return browser


def make_category(admin: Browser, **overrides) -> dict:
    body = {"slug": slug(), "name": "카테고리", **overrides}
    r = admin.post("/api/admin/categories", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def make_product(admin: Browser, category_id: str, **overrides) -> dict:
    body = {
        "category_id": category_id,
        "slug": slug(),
        "name": "상품",
        "price": 12000,
        "stock": 3,
        **overrides,
    }
    r = admin.post("/api/admin/products", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def upload_to_minio(presigned: dict, data: bytes, content_type: str) -> httpx.Response:
    # Same as the browser: every presigned field, then the file last. No cookies, no Origin games.
    fields = {**presigned["fields"], "Content-Type": content_type}
    return httpx.post(presigned["url"], data=fields, files={"file": ("x", data, content_type)})


def presign(admin: Browser, product_id: str, content_type: str = "image/png", size: int = 100):
    r = admin.post(
        f"/api/admin/products/{product_id}/images/uploads",
        json={"content_type": content_type, "size": size},
    )
    assert r.status_code == 201, r.text
    return r.json()


# --- the admin guard covers every /admin route, including ones added later ------------


def admin_routes() -> list[tuple[str, str]]:
    # The OpenAPI document is the stable public view of the route table: FastAPI keeps
    # included routers lazy, so app.routes does not list their routes.
    http_methods = {"get", "post", "put", "patch", "delete"}
    routes = [
        (method.upper(), path)
        for path, item in app.openapi()["paths"].items()
        if path.startswith("/admin")
        for method in item
        if method in http_methods
    ]
    assert routes, "no /admin routes found"
    # A route hidden from the schema would escape the loop above, so count the router too.
    declared = sum(len(r.methods - {"HEAD", "OPTIONS"}) for r in catalog_admin_router.routes)
    assert len(routes) == declared
    return routes


def concrete(path: str) -> str:
    out = path
    for part in path.split("/"):
        if part.startswith("{"):
            out = out.replace(part, str(uuid.uuid4()))
    return "/api" + out


@pytest.mark.parametrize(("method", "path"), admin_routes())
def test_customer_gets_403_on_every_admin_route(customer: Browser, method: str, path: str) -> None:
    r = customer.request(method, concrete(path), json={})
    assert r.status_code == 403, r.text
    assert r.json()["code"] == "FORBIDDEN"


@pytest.mark.parametrize(("method", "path"), admin_routes())
def test_expired_access_token_gets_401_on_every_admin_route(
    customer: Browser, method: str, path: str
) -> None:
    # A signed but expired token still carries the session family, so CSRF passes and the
    # guard itself answers 401.
    secret = settings.jwt_access_secret.get_secret_value()
    claims = jwt.decode(
        customer.jar["access_token"].value,
        secret,
        algorithms=["HS256"],
        options={"verify_exp": False},
    )
    expired = jwt.encode({**claims, "exp": claims["iat"] - 10}, secret, algorithm="HS256")
    customer.jar["access_token"] = Cookie(expired, customer.jar["access_token"].attrs)
    r = customer.request(method, concrete(path), json={})
    assert r.status_code == 401, r.text
    assert r.json()["code"] == "NOT_AUTHENTICATED"


@pytest.mark.parametrize(("method", "path"), admin_routes())
def test_anonymous_never_reaches_an_admin_route(browser: Browser, method: str, path: str) -> None:
    r = browser.request(method, concrete(path), json={})
    # Safe methods hit the guard (401). Unsafe ones have no session to bind a CSRF token to.
    expected = (401, "NOT_AUTHENTICATED") if method == "GET" else (403, "CSRF_FAILED")
    assert (r.status_code, r.json()["code"]) == expected


def test_demotion_takes_effect_without_relogin(admin: Browser) -> None:
    assert admin.get("/api/admin/categories").status_code == 200
    me = admin.get("/api/auth/me").json()
    subprocess.run(
        [
            "docker", "compose", "exec", "-T", "postgres", "psql", "-U", "app", "-d", "app",
            "-c", f"update users set role='customer' where id='{me['id']}'",
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    )  # fmt: skip
    assert admin.get("/api/admin/categories").status_code == 403


def test_promote_admin_cli_exits_1_for_unknown_user() -> None:
    r = subprocess.run(
        ["docker", "compose", "exec", "-T", "api", "python", "-m", "app.cli", "promote-admin",
         new_email()],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )  # fmt: skip
    assert r.returncode == 1


# --- categories and products ------------------------------------------------------------


def test_category_crud_and_slug_conflict(admin: Browser) -> None:
    cat = make_category(admin)
    assert (
        admin.post("/api/admin/categories", json={"slug": cat["slug"], "name": "x"}).json()["code"]
        == "SLUG_TAKEN"
    )

    r = admin.patch(f"/api/admin/categories/{cat['id']}", json={"name": "바뀜", "position": 2})
    assert r.status_code == 200
    assert (r.json()["name"], r.json()["position"]) == ("바뀜", 2)
    assert admin.patch(f"/api/admin/categories/{cat['id']}", json={"name": None}).status_code == 422
    assert admin.get("/api/admin/categories").status_code == 200
    assert any(c["id"] == cat["id"] for c in admin.get("/api/admin/categories").json())

    assert admin.delete(f"/api/admin/categories/{cat['id']}").status_code == 204
    assert admin.delete(f"/api/admin/categories/{cat['id']}").status_code == 404


def test_category_cannot_be_its_own_ancestor(admin: Browser) -> None:
    parent = make_category(admin)
    child = make_category(admin, parent_id=parent["id"])
    r = admin.patch(f"/api/admin/categories/{parent['id']}", json={"parent_id": child["id"]})
    assert r.status_code == 422


def test_deleting_a_category_in_use_is_409(admin: Browser) -> None:
    parent = make_category(admin)
    child = make_category(admin, parent_id=parent["id"])
    make_product(admin, child["id"])
    for cat in (parent, child):  # has a subcategory / has a product
        r = admin.delete(f"/api/admin/categories/{cat['id']}")
        assert r.status_code == 409, r.text
        assert r.json()["code"] == "CATEGORY_IN_USE"


def test_product_validation_and_conflicts(admin: Browser) -> None:
    cat = make_category(admin)
    base = {"category_id": cat["id"], "slug": slug(), "name": "n", "price": 1, "stock": 1}
    for bad in (
        {"price": -1},
        {"stock": -1},
        {"price": 10**12 + 1},
        {"slug": "Bad Slug"},
        {"status": "SOLD"},
        {"unknown": 1},
    ):
        assert admin.post("/api/admin/products", json={**base, **bad}).status_code == 422, bad
    r = admin.post("/api/admin/products", json={**base, "category_id": str(uuid.uuid4())})
    assert (r.status_code, r.json()["code"]) == (422, "INVALID_REFERENCE")

    assert admin.post("/api/admin/products", json=base).status_code == 201
    r = admin.post("/api/admin/products", json=base)
    assert (r.status_code, r.json()["code"]) == (409, "SLUG_TAKEN")


def test_product_patch_get_and_list(admin: Browser) -> None:
    cat = make_category(admin)
    p = make_product(admin, cat["id"])
    assert p["status"] == "DRAFT" and p["images"] == []

    r = admin.patch(f"/api/admin/products/{p['id']}", json={"price": 500, "stock": 0})
    assert r.status_code == 200, r.text
    assert (r.json()["price"], r.json()["stock"]) == (500, 0)
    assert r.json()["updated_at"] >= p["updated_at"]
    assert admin.get(f"/api/admin/products/{p['id']}").json()["price"] == 500
    assert admin.get(f"/api/admin/products/{uuid.uuid4()}").status_code == 404
    assert admin.get("/api/admin/products").json()[0]["id"] == p["id"]  # newest first


def test_draft_product_is_404_publicly_and_active_is_visible(admin: Browser) -> None:
    cat = make_category(admin, name="의류")
    p = make_product(admin, cat["id"], stock=0)
    anonymous = Browser(admin.http)
    assert anonymous.get(f"/api/products/{p['slug']}").status_code == 404

    admin.patch(f"/api/admin/products/{p['id']}", json={"status": "ACTIVE"})
    body = anonymous.get(f"/api/products/{p['slug']}").json()
    assert body["name"] == "상품" and body["price"] == 12000
    assert body["in_stock"] is False
    assert body["category"] == {"slug": cat["slug"], "name": "의류"}

    admin.patch(f"/api/admin/products/{p['id']}", json={"status": "ARCHIVED"})
    assert anonymous.get(f"/api/products/{p['slug']}").status_code == 404


# --- image upload -----------------------------------------------------------------------


def test_admin_uploads_image_and_it_shows_on_the_public_product(admin: Browser) -> None:
    cat = make_category(admin)
    p = make_product(admin, cat["id"], status="ACTIVE")
    png = tiny_png()

    presigned = presign(admin, p["id"], size=len(png))
    assert presigned["url"].startswith("http://localhost:9000/")
    posted = upload_to_minio(presigned, png, "image/png")
    assert posted.status_code == 204, posted.text

    r = admin.post(
        f"/api/admin/products/{p['id']}/images", json={"upload_id": presigned["upload_id"]}
    )
    assert r.status_code == 201, r.text
    image = r.json()
    assert image["content_type"] == "image/png"

    again = admin.post(
        f"/api/admin/products/{p['id']}/images", json={"upload_id": presigned["upload_id"]}
    )
    assert again.status_code == 201 and again.json()["id"] == image["id"]

    anonymous = Browser(admin.http)
    listed = anonymous.get(f"/api/products/{p['slug']}").json()["images"]
    assert [i["id"] for i in listed] == [image["id"]]
    fetched = httpx.get(listed[0]["url"])  # public bucket policy, no credentials
    assert fetched.status_code == 200
    assert fetched.content == png

    deleted = admin.delete(f"/api/admin/products/{p['id']}/images/{image['id']}")
    assert deleted.status_code == 204
    assert anonymous.get(f"/api/products/{p['slug']}").json()["images"] == []
    assert httpx.get(listed[0]["url"]).status_code in (403, 404)


def test_second_image_gets_the_next_position(admin: Browser) -> None:
    cat = make_category(admin)
    p = make_product(admin, cat["id"])
    positions = []
    for _ in range(2):
        presigned = presign(admin, p["id"])
        assert upload_to_minio(presigned, tiny_png(), "image/png").status_code == 204
        r = admin.post(
            f"/api/admin/products/{p['id']}/images", json={"upload_id": presigned["upload_id"]}
        )
        positions.append(r.json()["position"])
    assert positions == [0, 1]


def test_minio_rejects_oversize_and_wrong_type(admin: Browser) -> None:
    cat = make_category(admin)
    p = make_product(admin, cat["id"])
    presigned = presign(admin, p["id"], size=10)

    too_big = upload_to_minio(presigned, b"\0" * (MAX_IMAGE_BYTES + 1), "image/png")
    assert too_big.status_code == 400 and "EntityTooLarge" in too_big.text

    wrong_type = upload_to_minio(presigned, tiny_png(), "image/gif")
    assert wrong_type.status_code == 403  # Content-Type is pinned by the signed policy

    empty = upload_to_minio(presigned, b"", "image/png")
    assert empty.status_code == 400  # content-length-range starts at 1

    # None of the rejected uploads created an object, so confirm refuses.
    r = admin.post(
        f"/api/admin/products/{p['id']}/images", json={"upload_id": presigned["upload_id"]}
    )
    assert (r.status_code, r.json()["code"]) == (422, "UPLOAD_INVALID")


def test_presign_rejects_unlisted_type_and_bad_size(admin: Browser) -> None:
    cat = make_category(admin)
    p = make_product(admin, cat["id"])
    url = f"/api/admin/products/{p['id']}/images/uploads"
    assert admin.post(url, json={"content_type": "image/gif", "size": 10}).status_code == 422
    assert admin.post(url, json={"content_type": "image/png", "size": 0}).status_code == 422
    big = {"content_type": "image/png", "size": MAX_IMAGE_BYTES + 1}
    assert admin.post(url, json=big).status_code == 422
    unknown = admin.post(
        f"/api/admin/products/{uuid.uuid4()}/images/uploads",
        json={"content_type": "image/png", "size": 10},
    )
    assert unknown.status_code == 404


def test_upload_is_bound_to_its_product(admin: Browser) -> None:
    cat = make_category(admin)
    a, b = make_product(admin, cat["id"]), make_product(admin, cat["id"])
    presigned = presign(admin, a["id"])
    assert upload_to_minio(presigned, tiny_png(), "image/png").status_code == 204
    r = admin.post(
        f"/api/admin/products/{b['id']}/images", json={"upload_id": presigned["upload_id"]}
    )
    assert (r.status_code, r.json()["code"]) == (422, "UPLOAD_INVALID")
