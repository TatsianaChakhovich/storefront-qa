"""Negative and edge-case API tests: bad input, boundaries, abuse and concurrency."""

from __future__ import annotations

import concurrent.futures

import pytest

from tests.support.data import (
    DISCOUNT_CODE,
    EXACTLY_FREE_SHIPPING,
    LIMITED_HOODIE,
    MAX_QUANTITY,
    WATER_BOTTLE,
    new_cart_id,
    unique_email,
)

pytestmark = pytest.mark.api


# Cart id boundaries (valid: 8-64 letters, digits or dashes) -------------------


@pytest.mark.parametrize(
    ("cart_id", "status"),
    [
        pytest.param("a" * 7, 400, id="7-chars-too-short"),
        pytest.param("a" * 8, 200, id="8-chars-min"),
        pytest.param("a" * 64, 200, id="64-chars-max"),
        pytest.param("a" * 65, 400, id="65-chars-too-long"),
        pytest.param("cart_with_underscore", 400, id="underscore"),
        pytest.param("cart%20with%20spaces", 400, id="spaces"),
        pytest.param("cart';DROP--x", 400, id="sql-like"),
    ],
)
def test_cart_id_boundaries(api, cart_id, status):
    assert api.cart(cart_id).status_code == status


# Quantity: wrong types and out-of-range values --------------------------------


@pytest.mark.parametrize(
    "quantity",
    [
        pytest.param(None, id="missing"),
        pytest.param("1", id="string-number"),
        pytest.param(True, id="boolean"),
        pytest.param(1.0, id="float"),
        pytest.param([1], id="list"),
        pytest.param({"n": 1}, id="object"),
        pytest.param(-1, id="negative"),
        pytest.param(MAX_QUANTITY + 1, id="above-max"),
        pytest.param(10**12, id="huge"),
    ],
)
def test_bad_quantities_are_rejected(api, cart_id, quantity):
    response = api.set_item(cart_id, WATER_BOTTLE.id, quantity)
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_quantity"
    assert api.cart(cart_id).json()["lines"] == [], "nothing may be added on a rejected request"


def test_missing_body_is_rejected(api, cart_id):
    response = api.raw("PUT", f"/api/carts/{cart_id}/items/{WATER_BOTTLE.id}")
    assert response.status_code == 400


def test_body_must_be_a_json_object(api, cart_id):
    response = api.raw(
        "PUT",
        f"/api/carts/{cart_id}/items/{WATER_BOTTLE.id}",
        data="[1, 2, 3]",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_body"


def test_adding_unknown_product_returns_404(api, cart_id):
    response = api.set_item(cart_id, "p-999", 1)
    assert response.status_code == 404
    assert response.json()["error"] == "product_not_found"


def test_adding_exactly_all_stock_is_allowed(api, cart_id, stock_of):
    stock = stock_of(LIMITED_HOODIE)
    if stock == 0 or stock > MAX_QUANTITY:
        pytest.skip("needs 1-10 hoodies in stock")
    response = api.set_item(cart_id, LIMITED_HOODIE.id, stock)
    assert response.status_code == 200
    api.remove_item(cart_id, LIMITED_HOODIE.id)  # never buy the hoodie


# Wrong methods and routes ------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/products"),
        ("DELETE", "/api/products/p-001"),
        ("GET", "/api/carts/cart-12345678/checkout"),
        ("PATCH", "/api/carts/cart-12345678/items/p-001"),
    ],
)
def test_unsupported_method_returns_404(api, method, path):
    response = api.raw(method, path)
    assert response.status_code in (404, 405)


# Checkout edge cases -----------------------------------------------------------


@pytest.mark.parametrize(
    "email",
    [None, "", " ", "plainaddress", "@no-user.com", "no-at-sign.com", "two@@at.com"],
    ids=["none", "empty", "space", "no-domain", "no-user", "no-at", "double-at"],
)
def test_checkout_rejects_bad_emails(api, make_cart, email):
    cart_id = make_cart({WATER_BOTTLE: 1})
    response = api.checkout(cart_id, email)
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_email"


def test_discount_code_is_trimmed_and_case_insensitive(api, make_cart):
    cart_id = make_cart(EXACTLY_FREE_SHIPPING)
    response = api.checkout(cart_id, unique_email(), f"  {DISCOUNT_CODE.lower()}  ")
    assert response.status_code == 201
    assert response.json()["discount_code"] == DISCOUNT_CODE


def test_empty_discount_code_means_no_discount(api, make_cart):
    cart_id = make_cart(EXACTLY_FREE_SHIPPING)
    order = api.checkout(cart_id, unique_email(), "").json()
    assert order["discount_cents"] == 0


def test_html_in_input_is_not_reflected_unescaped(api, make_cart):
    cart_id = make_cart({WATER_BOTTLE: 1})
    response = api.checkout(cart_id, unique_email(), "<script>alert(1)</script>")
    assert response.status_code == 400
    assert response.headers["Content-Type"].startswith("application/json")


def test_second_checkout_of_same_cart_fails(api, make_cart):
    cart_id = make_cart({WATER_BOTTLE: 1})
    assert api.checkout(cart_id, unique_email()).status_code == 201
    second = api.checkout(cart_id, unique_email())
    assert second.status_code == 400
    assert second.json()["error"] == "empty_cart"


def test_concurrent_checkouts_create_only_one_order(api, make_cart, stock_of):
    """Regression test: double-clicking 'Place order' used to create duplicate orders."""
    for _ in range(5):  # repeat, because races don't show up every time
        cart_id = make_cart({WATER_BOTTLE: 1})
        before = stock_of(WATER_BOTTLE)
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            statuses = list(
                pool.map(lambda c: api.checkout(c, unique_email()).status_code, [cart_id] * 5)
            )
        assert statuses.count(201) == 1, statuses
        assert set(statuses) <= {201, 400, 409}
        assert stock_of(WATER_BOTTLE) == before - 1


def test_changing_cart_between_review_and_checkout_uses_latest_cart(api):
    cart_id = new_cart_id()
    api.set_item(cart_id, WATER_BOTTLE.id, 1)
    api.set_item(cart_id, WATER_BOTTLE.id, 3)
    order = api.checkout(cart_id, unique_email()).json()
    assert order["lines"][0]["quantity"] == 3
