"""Shared HTTP helpers for tests that drive the running compose stack through :3000/api.

httpx's cookie jar refuses Secure cookies over plain http, so Browser keeps cookies by
name with their attributes and sends them by path.
"""

import os
import uuid
from dataclasses import dataclass, field
from http.cookies import SimpleCookie

import httpx2 as httpx

WEB_URL = os.environ.get("WEB_URL", "http://localhost:3000")
ORIGIN = WEB_URL
PASSWORD = "correct-horse-battery"


@dataclass
class Cookie:
    value: str
    attrs: dict[str, str | bool]


@dataclass
class Browser:
    """A minimal same-origin browser: keeps cookies, sends Origin and the CSRF header."""

    http: httpx.Client
    jar: dict[str, Cookie] = field(default_factory=dict)
    raw_set_cookie: list[str] = field(default_factory=list)

    def _absorb(self, response: httpx.Response) -> None:
        self.raw_set_cookie = response.headers.get_list("set-cookie")
        for header in self.raw_set_cookie:
            parsed = SimpleCookie()
            parsed.load(header)
            for name, morsel in parsed.items():
                attrs: dict[str, str | bool] = {
                    k.lower(): v for k, v in morsel.items() if v not in ("", False)
                }
                if morsel["max-age"] == "0":
                    self.jar.pop(name, None)
                else:
                    self.jar[name] = Cookie(morsel.value, attrs)

    def _cookie_header(self, path: str) -> str:
        return "; ".join(
            f"{name}={c.value}"
            for name, c in self.jar.items()
            if path.startswith(str(c.attrs.get("path", "/")))
        )

    def request(self, method: str, path: str, *, csrf: bool = True, **kw) -> httpx.Response:
        headers = dict(kw.pop("headers", {}))
        headers.setdefault("Origin", ORIGIN)
        if csrf and "csrf_token" in self.jar:
            headers.setdefault("X-CSRF-Token", self.jar["csrf_token"].value)
        cookie = self._cookie_header(path)
        if cookie:
            headers["Cookie"] = cookie
        response = self.http.request(method, path, headers=headers, **kw)
        self._absorb(response)
        return response

    def clone(self) -> "Browser":
        """A second tab, or an attacker, holding a copy of today's cookies."""
        return Browser(self.http, dict(self.jar))

    def post(self, path: str, **kw) -> httpx.Response:
        return self.request("POST", path, **kw)

    def get(self, path: str, **kw) -> httpx.Response:
        return self.request("GET", path, **kw)

    def patch(self, path: str, **kw) -> httpx.Response:
        return self.request("PATCH", path, **kw)

    def delete(self, path: str, **kw) -> httpx.Response:
        return self.request("DELETE", path, **kw)


def new_email() -> str:
    return f"pytest-{uuid.uuid4().hex[:12]}@example.com"


def register(b: Browser, email: str, password: str = PASSWORD) -> httpx.Response:
    return b.post("/api/auth/register", json={"email": email, "password": password, "name": "T"})


def login(b: Browser, email: str, password: str = PASSWORD) -> httpx.Response:
    return b.post("/api/auth/login", json={"email": email, "password": password})
