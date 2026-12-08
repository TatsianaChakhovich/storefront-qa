"""API contract tests for health and the product catalog."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.api

PRODUCT_FIELDS = {"id", "name", "description", "price_cents", "stock"}


@pytest.mark.smoke
def test_health_is_ok(api):
    response = api.health()
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.smoke
def test_products_are_listed_with_expected_fields(api):
    response = api.products()
    assert response.status_code == 200
    products = response.json()["products"]
    assert len(products) >= 5
    for product in products:
        assert set(product) == PRODUCT_FIELDS
        assert isinstance(product["price_cents"], int) and product["price_cents"] > 0
        assert isinstance(product["stock"], int) and product["stock"] >= 0


def test_products_are_sorted_by_id(api):
    ids = [p["id"] for p in api.products().json()["products"]]
    assert ids == sorted(ids)


def test_get_single_product(api):
    response = api.product("p-001")
    assert response.status_code == 200
    assert response.json()["name"] == "Yoga Mat"


def test_unknown_product_returns_404(api):
    response = api.product("p-does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"] == "product_not_found"


def test_unknown_route_returns_404(api):
    response = api.raw("GET", "/api/unknown")
    assert response.status_code == 404


def test_cors_header_is_present(api):
    # Browsers send an Origin header on cross-site requests. API Gateway adds
    # CORS headers only when it sees one, so the test sends it too.
    response = api.raw("GET", "/api/products", headers={"Origin": "https://example.com"})
    assert response.headers.get("Access-Control-Allow-Origin") == "*"


@pytest.mark.smoke
def test_products_respond_quickly(api):
    """A simple latency budget. Generous, so it catches regressions, not noise."""
    response = api.products()
    assert response.elapsed.total_seconds() < 3
