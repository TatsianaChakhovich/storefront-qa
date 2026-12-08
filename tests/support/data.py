"""Test data and small helpers shared by API and UI tests.

Keeping names, prices and rules in one place means a catalog change is a
one-line fix here instead of edits across many tests.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

FREE_SHIPPING_THRESHOLD_CENTS = 5000
SHIPPING_FEE_CENTS = 500
MAX_QUANTITY = 10
DISCOUNT_CODE = "SAVE10"


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    price_cents: int


YOGA_MAT = Product("p-001", "Yoga Mat", 2999)
JUMP_ROPE = Product("p-002", "Jump Rope", 2000)
WATER_BOTTLE = Product("p-003", "Water Bottle", 1500)
FOAM_ROLLER = Product("p-004", "Foam Roller", 2500)
LIMITED_HOODIE = Product("p-005", "Limited Hoodie", 6000)  # low stock, never bought by tests

ALL_PRODUCTS = [YOGA_MAT, JUMP_ROPE, WATER_BOTTLE, FOAM_ROLLER, LIMITED_HOODIE]

# Carts that land exactly on the free-shipping / discount boundary.
JUST_BELOW_FREE_SHIPPING = {YOGA_MAT: 1, JUMP_ROPE: 1}  # $49.99
EXACTLY_FREE_SHIPPING = {FOAM_ROLLER: 2}  # $50.00


def money(cents: int) -> str:
    """Format cents the way the UI does: 4999 -> '$49.99'."""
    return f"${cents / 100:.2f}"


def subtotal_of(items: dict[Product, int]) -> int:
    return sum(product.price_cents * qty for product, qty in items.items())


def expected_shipping(subtotal_cents: int) -> int:
    if subtotal_cents == 0 or subtotal_cents >= FREE_SHIPPING_THRESHOLD_CENTS:
        return 0
    return SHIPPING_FEE_CENTS


def unique_email(prefix: str = "qa") -> str:
    return f"{prefix}+{uuid.uuid4().hex[:8]}@example.com"


def new_cart_id() -> str:
    return f"test-{uuid.uuid4()}"
