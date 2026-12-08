"""API tests for the cart and checkout flow, including boundaries and error cases."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.api


@pytest.mark.smoke
def test_add_update_and_remove_item(api, cart_id):
    added = api.set_item(cart_id, "p-003", 1)
    assert added.status_code == 200
    assert added.json()["item_count"] == 1

    updated = api.set_item(cart_id, "p-003", 3).json()
    assert updated["lines"][0]["quantity"] == 3
    assert updated["subtotal_cents"] == 4500

    removed = api.remove_item(cart_id, "p-003")
    assert removed.status_code == 200
    assert removed.json()["lines"] == []


@pytest.mark.parametrize(
    ("items", "expected_shipping"),
    [
        pytest.param({"p-001": 1, "p-002": 1}, 500, id="4999-pays-shipping"),
        pytest.param({"p-004": 2}, 0, id="5000-ships-free"),
    ],
)
def test_free_shipping_boundary(api, cart_id, items, expected_shipping):
    for product_id, qty in items.items():
        cart = api.set_item(cart_id, product_id, qty).json()
    assert cart["shipping_cents"] == expected_shipping


@pytest.mark.parametrize("quantity", [-1, 11, 1.5, "two"])
def test_invalid_quantity_returns_400(api, cart_id, quantity):
    response = api.set_item(cart_id, "p-001", quantity)
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_quantity"


def test_quantity_above_stock_returns_409(api, cart_id):
    stock = api.product("p-005").json()["stock"]
    if stock >= 10:
        pytest.skip("Limited Hoodie stock is unexpectedly high")
    response = api.set_item(cart_id, "p-005", stock + 1)
    assert response.status_code == 409
    assert response.json()["error"] == "out_of_stock"


def test_invalid_cart_id_returns_400(api):
    response = api.cart("bad")
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_cart_id"


def test_removing_item_not_in_cart_returns_404(api, cart_id):
    response = api.remove_item(cart_id, "p-001")
    assert response.status_code == 404


def test_checkout_creates_order_and_empties_cart(api, cart_id):
    api.set_item(cart_id, "p-003", 1)
    response = api.checkout(cart_id, "buyer@example.com")
    assert response.status_code == 201
    order = response.json()
    assert order["id"].startswith("ord-")
    assert order["total_cents"] == 1500 + 500

    assert api.cart(cart_id).json()["lines"] == []
    fetched = api.order(order["id"])
    assert fetched.status_code == 200
    assert fetched.json()["total_cents"] == order["total_cents"]


def test_checkout_with_discount_code(api, cart_id):
    api.set_item(cart_id, "p-004", 2)
    order = api.checkout(cart_id, "saver@example.com", "save10").json()
    assert order["discount_cents"] == 500
    assert order["shipping_cents"] == 0
    assert order["total_cents"] == 4500


def test_checkout_discount_below_minimum_returns_400(api, cart_id):
    api.set_item(cart_id, "p-001", 1)
    api.set_item(cart_id, "p-002", 1)
    response = api.checkout(cart_id, "saver@example.com", "SAVE10")
    assert response.status_code == 400
    assert response.json()["error"] == "discount_minimum_not_met"
    assert api.cart(cart_id).json()["item_count"] == 2, "cart must be kept after a failed checkout"


def test_checkout_empty_cart_returns_400(api, cart_id):
    response = api.checkout(cart_id)
    assert response.status_code == 400
    assert response.json()["error"] == "empty_cart"


def test_checkout_invalid_email_returns_400(api, cart_id):
    api.set_item(cart_id, "p-003", 1)
    response = api.checkout(cart_id, "not-an-email")
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_email"


def test_checkout_reduces_stock(api, cart_id):
    before = api.product("p-003").json()["stock"]
    api.set_item(cart_id, "p-003", 2)
    assert api.checkout(cart_id).status_code == 201
    assert api.product("p-003").json()["stock"] == before - 2


def test_malformed_json_returns_400(api, cart_id):
    response = api.raw(
        "PUT",
        f"/api/carts/{cart_id}/items/p-001",
        data="{not json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_json"


def test_unknown_order_returns_404(api):
    assert api.order("ord-missing").status_code == 404
