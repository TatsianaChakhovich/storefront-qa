"""Shared fixtures.

Targets are set with environment variables so the same tests run locally,
in CI against the local server, and after deployment against AWS:

    API_URL  base URL of the API   (default http://localhost:8000)
    WEB_URL  base URL of the site  (default http://localhost:8000)
"""

from __future__ import annotations

import os

import pytest

from tests.support.api_client import StoreApi
from tests.support.data import Product, new_cart_id


@pytest.fixture(scope="session")
def api_url() -> str:
    return os.environ.get("API_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session")
def web_url() -> str:
    return os.environ.get("WEB_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session")
def api(api_url) -> StoreApi:
    return StoreApi(api_url)


@pytest.fixture
def cart_id() -> str:
    """A fresh cart for every test, so tests never share state."""
    return new_cart_id()


@pytest.fixture
def make_cart(api):
    """Factory: build a cart through the API in one call.

    cart_id = make_cart({YOGA_MAT: 1, JUMP_ROPE: 2})
    """

    def _make(items: dict[Product, int], cart_id: str | None = None) -> str:
        cart_id = cart_id or new_cart_id()
        for product, qty in items.items():
            response = api.set_item(cart_id, product.id, qty)
            assert response.status_code == 200, response.text
        return cart_id

    return _make


@pytest.fixture
def stock_of(api):
    """Helper: current stock of a product, read from the API."""

    def _stock(product: Product) -> int:
        return api.product(product.id).json()["stock"]

    return _stock
