"""Auth tests against the running compose stack, through the web's /api rewrite.

This is the path the browser takes, so cookie Path=/api/auth is exercised for real.
The stack must be up (verify-shop step 1 does that). WEB_URL overrides the base URL.
"""

import time

import pytest
from helpers import PASSWORD, Browser, Cookie, login, new_email, register

# --- register ----------------------------------------------------------------


def test_register_returns_user_without_password(browser: Browser) -> None:
    email = new_email()
    r = register(browser, email)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email"] == email
    assert body["role"] == "customer"
    assert "password" not in r.text and "password_hash" not in r.text


def test_register_duplicate_email_is_409(browser: Browser) -> None:
    email = new_email()
    assert register(browser, email).status_code == 201
    r = register(browser, email)
    assert r.status_code == 409
    assert r.json()["code"] == "EMAIL_TAKEN"


def test_register_duplicate_email_ignores_case(browser: Browser) -> None:
    email = new_email()
    assert register(browser, email).status_code == 201
    r = register(browser, email.upper().replace("EXAMPLE.COM", "example.com"))
    assert r.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": PASSWORD, "name": "T"},
        {"email": "a@example.com", "password": "short", "name": "T"},
        {"email": "a@example.com", "password": PASSWORD, "name": ""},
        {"email": "a@example.com", "password": PASSWORD, "name": "T", "role": "admin"},
    ],
)
def test_register_rejects_invalid_input_with_422(browser: Browser, payload: dict) -> None:
    assert browser.post("/api/auth/register", json=payload).status_code == 422


# --- login -------------------------------------------------------------------


def test_login_sets_httponly_secure_cookies(browser: Browser) -> None:
    email = new_email()
    register(browser, email)
    r = login(browser, email)
    assert r.status_code == 200, r.text

    access = browser.jar["access_token"].attrs
    assert access["httponly"] is True
    assert access["secure"] is True
    assert access["samesite"] == "lax"
    assert access["path"] == "/"

    refresh = browser.jar["refresh_token"].attrs
    assert refresh["httponly"] is True
    assert refresh["secure"] is True
    assert refresh["samesite"] == "strict"
    assert refresh["path"] == "/api/auth"

    csrf = browser.jar["csrf_token"].attrs
    assert "httponly" not in csrf  # the client must be able to read it
    assert csrf["secure"] is True

    # Raw header check, independent of the parser above.
    raw = {h.split("=", 1)[0]: h for h in browser.raw_set_cookie}
    assert "HttpOnly" in raw["access_token"]
    assert "HttpOnly" in raw["refresh_token"]


def test_login_wrong_password_is_401_and_sets_no_cookies(browser: Browser) -> None:
    email = new_email()
    register(browser, email)
    r = login(browser, email, "wrong-password")
    assert r.status_code == 401
    assert r.json()["code"] == "INVALID_CREDENTIALS"
    assert r.headers.get_list("set-cookie") == []


def test_login_unknown_email_is_same_401(browser: Browser) -> None:
    r = login(browser, new_email())
    assert r.status_code == 401
    assert r.json()["code"] == "INVALID_CREDENTIALS"


# --- protected API and logout ---------------------------------------------------


def test_me_requires_login(browser: Browser) -> None:
    assert browser.get("/api/auth/me").status_code == 401


def test_me_after_login(logged_in: Browser) -> None:
    assert logged_in.get("/api/auth/me").status_code == 200


def test_logout_then_protected_api_is_401(logged_in: Browser) -> None:
    r = logged_in.post("/api/auth/logout")
    assert r.status_code == 204
    assert "access_token" not in logged_in.jar
    assert "refresh_token" not in logged_in.jar
    assert logged_in.get("/api/auth/me").status_code == 401


def test_logout_revokes_refresh_token(logged_in: Browser) -> None:
    stolen = logged_in.clone()
    assert logged_in.post("/api/auth/logout").status_code == 204
    # Replay the pre-logout refresh token, as a thief holding a copy would.
    assert stolen.post("/api/auth/refresh").status_code == 401


# --- refresh -----------------------------------------------------------------


def test_refresh_rotates_tokens(logged_in: Browser) -> None:
    old_refresh = logged_in.jar["refresh_token"].value
    r = logged_in.post("/api/auth/refresh")
    assert r.status_code == 200
    assert logged_in.jar["refresh_token"].value != old_refresh
    assert logged_in.jar["refresh_token"].attrs["httponly"] is True
    assert logged_in.get("/api/auth/me").status_code == 200


def test_refresh_concurrent_replay_within_grace_is_204(logged_in: Browser) -> None:
    other_tab = logged_in.clone()
    assert logged_in.post("/api/auth/refresh").status_code == 200
    # A second tab sends the same old token right after: no cookies, no logout.
    r = other_tab.post("/api/auth/refresh")
    assert r.status_code == 204
    assert r.headers.get_list("set-cookie") == []
    # The rotated session is still alive.
    assert logged_in.post("/api/auth/refresh").status_code == 200


def test_refresh_reuse_after_grace_revokes_family(logged_in: Browser) -> None:
    stolen = logged_in.clone()
    assert logged_in.post("/api/auth/refresh").status_code == 200
    time.sleep(31)  # past the 30 s grace window
    assert stolen.post("/api/auth/refresh").status_code == 401
    # Reuse kills the whole family, including the legitimately rotated token.
    assert logged_in.post("/api/auth/refresh").status_code == 401


# --- CSRF --------------------------------------------------------------------


def test_login_from_foreign_origin_is_403(browser: Browser) -> None:
    r = browser.post(
        "/api/auth/login",
        json={"email": new_email(), "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 403
    assert r.json()["code"] == "CSRF_FAILED"


def test_unsafe_request_without_csrf_header_is_403(logged_in: Browser) -> None:
    r = logged_in.post("/api/auth/logout", csrf=False)
    assert r.status_code == 403
    assert "access_token" in logged_in.jar  # nothing was cleared


def test_csrf_token_from_another_session_is_403(logged_in: Browser) -> None:
    # A valid csrf token minted for a different session family must not work here.
    other = Browser(logged_in.http)
    email = new_email()
    register(other, email)
    login(other, email)
    foreign = other.jar["csrf_token"].value
    logged_in.jar["csrf_token"] = Cookie(foreign, logged_in.jar["csrf_token"].attrs)
    assert logged_in.post("/api/auth/logout").status_code == 403
