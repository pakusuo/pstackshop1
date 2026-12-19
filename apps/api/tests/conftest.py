import os

import httpx2 as httpx
import pytest
from helpers import WEB_URL, Browser, login, new_email, register

# Settings has no default secrets. Give the in-process app the same dev values compose uses.
os.environ.setdefault("JWT_ACCESS_SECRET", "dev-access-secret-change-me-0123456789abcdef")
os.environ.setdefault("JWT_REFRESH_SECRET", "dev-refresh-secret-change-me-0123456789abcdef")
os.environ.setdefault("CSRF_SECRET", "dev-csrf-secret-change-me-0123456789abcdef")


@pytest.fixture
def browser():
    with httpx.Client(base_url=WEB_URL, timeout=15) as http:
        yield Browser(http)


@pytest.fixture
def logged_in(browser: Browser) -> Browser:
    email = new_email()
    assert register(browser, email).status_code == 201
    assert login(browser, email).status_code == 200
    return browser
