"""Fast unit tests for the business rules (no network, no AWS)."""

from __future__ import annotations

import pytest
from store.repository import InMemoryRepository
from store.service import (
    MAX_QUANTITY_PER_ITEM,
    NotFoundError,
    OutOfStockError,
    StoreService,
    ValidationError,
)

pytestmark = pytest.mark.unit

CART = "cart-unit-0001"


@pytest.fixture
def service() -> StoreService:
    return StoreService(InMemoryRepository())


# Pricing boundaries --------------------------------------------------------


@pytest.mark.parametrize(
    ("items", "expected_subtotal", "expected_shipping"),
    [
        pytest.param({"p-003": 1}, 1500, 500, id="well-below-threshold"),
        pytest.param({"p-001": 1, "p-002": 1}, 4999, 500, id="1-cent-below-threshold"),
        pytest.param({"p-004": 2}, 5000, 0, id="exactly-at-threshold"),
        pytest.param({"p-005": 1}, 6000, 0, id="above-threshold"),
    ],
)
def test_free_shipping_boundary(service, items, expected_subtotal, expected_shipping):
    for product_id, qty in items.items():
        cart = service.set_item(CART, product_id, qty)
    assert cart["subtotal_cents"] == expected_subtotal
    assert cart["shipping_cents"] == expected_shipping
    assert cart["total_cents"] == expected_subtotal + expected_shipping


def test_empty_cart_has_no_shipping(service):
    cart = service.get_cart(CART)
    assert cart["lines"] == []
    assert cart["total_cents"] == 0


# Quantity validation (equivalence classes + boundaries) ----------------------


@pytest.mark.parametrize("quantity", [1, 2, MAX_QUANTITY_PER_ITEM])
def test_valid_quantities_are_accepted(service, quantity):
    cart = service.set_item(CART, "p-001", quantity)
    assert cart["lines"][0]["quantity"] == quantity


@pytest.mark.parametrize("quantity", [-1, MAX_QUANTITY_PER_ITEM + 1, 2.5, "3", None, True])
def test_invalid_quantities_are_rejected(service, quantity):
    with pytest.raises(ValidationError) as err:
        service.set_item(CART, "p-001", quantity)
    assert err.value.code == "invalid_quantity"


def test_quantity_zero_removes_line(service):
    service.set_item(CART, "p-001", 2)
    cart = service.set_item(CART, "p-001", 0)
    assert cart["lines"] == []


def test_quantity_above_stock_is_out_of_stock(service):
    with pytest.raises(OutOfStockError):
        service.set_item(CART, "p-005", 4)  # only 3 in stock


@pytest.mark.parametrize("bad_id", ["short", "has space here", "x" * 65, ""])
def test_invalid_cart_ids_are_rejected(service, bad_id):
    with pytest.raises(ValidationError):
        service.get_cart(bad_id)


def test_unknown_product_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.set_item(CART, "p-999", 1)


# Discounts -------------------------------------------------------------------


def test_discount_applies_at_minimum(service):
    service.set_item(CART, "p-004", 2)  # 5000
    summary = service._summary(CART, {"p-004": 2}, "save10")
    assert summary["discount_cents"] == 500
    assert summary["discount_code"] == "SAVE10"
    assert summary["total_cents"] == 4500


def test_discount_rejected_below_minimum(service):
    with pytest.raises(ValidationError) as err:
        service._summary(CART, {"p-001": 1, "p-002": 1}, "SAVE10")  # 4999
    assert err.value.code == "discount_minimum_not_met"


def test_unknown_discount_code(service):
    with pytest.raises(ValidationError) as err:
        service._summary(CART, {"p-004": 2}, "FREESTUFF")
    assert err.value.code == "invalid_discount_code"


# Checkout --------------------------------------------------------------------


def test_checkout_creates_order_decrements_stock_and_empties_cart(service):
    before = service.get_product("p-003")["stock"]
    service.set_item(CART, "p-003", 2)
    order = service.checkout(CART, "buyer@example.com")

    assert order["total_cents"] == 1500 * 2 + 500
    assert service.get_product("p-003")["stock"] == before - 2
    assert service.get_cart(CART)["lines"] == []
    assert service.get_order(order["id"])["email"] == "buyer@example.com"


def test_checkout_empty_cart_fails(service):
    with pytest.raises(ValidationError) as err:
        service.checkout(CART, "buyer@example.com")
    assert err.value.code == "empty_cart"


@pytest.mark.parametrize("email", [None, "", "not-an-email", "a@b", "a b@c.com"])
def test_checkout_requires_valid_email(service, email):
    service.set_item(CART, "p-003", 1)
    with pytest.raises(ValidationError) as err:
        service.checkout(CART, email)
    assert err.value.code == "invalid_email"


def test_checkout_fails_when_stock_runs_out_between_add_and_checkout(service):
    service.set_item("cart-buyer-aaaa", "p-005", 3)
    service.set_item("cart-buyer-bbbb", "p-005", 1)
    service.checkout("cart-buyer-aaaa", "first@example.com")  # buys all 3

    with pytest.raises(OutOfStockError):
        service.checkout("cart-buyer-bbbb", "second@example.com")
    assert service.get_product("p-005")["stock"] == 0


# Concurrency ----------------------------------------------------------------


def test_checkout_rejects_cart_changed_after_it_was_read(service):
    """Simulates two checkouts racing: the second one sees a stale cart version."""
    from store.service import CartChangedError

    service.set_item(CART, "p-003", 1)
    items, version = service.repo.get_cart_state(CART)
    service.set_item(CART, "p-003", 2)  # cart changes after it was read

    assert service.repo.place_order({"id": "ord-x"}, items, CART, version) == "cart_changed"
    with pytest.raises(CartChangedError):
        original = service.repo.get_cart_state
        service.repo.get_cart_state = lambda _cart_id: (items, version)
        try:
            service.checkout(CART, "buyer@example.com")
        finally:
            service.repo.get_cart_state = original


def test_cart_version_increases_on_every_change(service):
    service.set_item(CART, "p-003", 1)
    _, v1 = service.repo.get_cart_state(CART)
    service.set_item(CART, "p-003", 2)
    _, v2 = service.repo.get_cart_state(CART)
    assert v2 == v1 + 1
