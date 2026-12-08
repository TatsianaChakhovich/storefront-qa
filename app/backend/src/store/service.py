"""Business rules for products, carts and checkout."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

FREE_SHIPPING_THRESHOLD_CENTS = 5000
SHIPPING_FEE_CENTS = 500
MAX_QUANTITY_PER_ITEM = 10
DISCOUNT_CODES = {
    "SAVE10": {"percent": 10, "min_subtotal_cents": 5000},
}

_CART_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class StoreError(Exception):
    """Base error. `status` maps to the HTTP status code."""

    status = 400

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class ValidationError(StoreError):
    status = 400


class NotFoundError(StoreError):
    status = 404


class OutOfStockError(StoreError):
    status = 409


class CartChangedError(StoreError):
    status = 409


class StoreService:
    def __init__(self, repository):
        self.repo = repository

    # Products -------------------------------------------------------------
    def list_products(self) -> list[dict]:
        return sorted(self.repo.list_products(), key=lambda p: p["id"])

    def get_product(self, product_id: str) -> dict:
        product = self.repo.get_product(product_id)
        if product is None:
            raise NotFoundError("product_not_found", f"Product {product_id} does not exist")
        return product

    # Cart -----------------------------------------------------------------
    def get_cart(self, cart_id: str) -> dict:
        self._check_cart_id(cart_id)
        return self._summary(cart_id, self.repo.get_cart(cart_id))

    def set_item(self, cart_id: str, product_id: str, quantity) -> dict:
        """Set the quantity of one product in the cart. Quantity 0 removes it."""
        self._check_cart_id(cart_id)
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise ValidationError("invalid_quantity", "Quantity must be a whole number")
        if quantity < 0 or quantity > MAX_QUANTITY_PER_ITEM:
            raise ValidationError(
                "invalid_quantity",
                f"Quantity must be between 0 and {MAX_QUANTITY_PER_ITEM}",
            )
        product = self.get_product(product_id)
        if quantity > product["stock"]:
            raise OutOfStockError(
                "out_of_stock",
                f"Only {product['stock']} of {product['name']} left in stock",
            )
        items = self.repo.get_cart(cart_id)
        if quantity == 0:
            items.pop(product_id, None)
        else:
            items[product_id] = quantity
        self.repo.save_cart(cart_id, items)
        return self._summary(cart_id, items)

    def remove_item(self, cart_id: str, product_id: str) -> dict:
        self._check_cart_id(cart_id)
        items = self.repo.get_cart(cart_id)
        if product_id not in items:
            raise NotFoundError("item_not_in_cart", f"Product {product_id} is not in the cart")
        items.pop(product_id)
        self.repo.save_cart(cart_id, items)
        return self._summary(cart_id, items)

    # Checkout -------------------------------------------------------------
    def checkout(self, cart_id: str, email: str | None, discount_code: str | None = None) -> dict:
        self._check_cart_id(cart_id)
        items, version = self.repo.get_cart_state(cart_id)
        if not items:
            raise ValidationError("empty_cart", "Cart is empty")
        if not email or not _EMAIL.match(str(email)):
            raise ValidationError("invalid_email", "A valid email is required")
        summary = self._summary(cart_id, items, discount_code)
        order = {
            "id": f"ord-{uuid.uuid4().hex[:12]}",
            "email": email,
            "lines": summary["lines"],
            "subtotal_cents": summary["subtotal_cents"],
            "discount_cents": summary["discount_cents"],
            "shipping_cents": summary["shipping_cents"],
            "total_cents": summary["total_cents"],
            "discount_code": summary["discount_code"],
            "created_at": datetime.now(UTC).isoformat(),
        }
        result = self.repo.place_order(order, items, cart_id, version)
        if result == "cart_changed":
            raise CartChangedError(
                "cart_changed", "Your cart changed during checkout. Please review it and try again."
            )
        if result == "out_of_stock":
            raise OutOfStockError(
                "out_of_stock", "One or more items sold out before checkout finished"
            )
        return order

    def get_order(self, order_id: str) -> dict:
        order = self.repo.get_order(order_id)
        if order is None:
            raise NotFoundError("order_not_found", f"Order {order_id} does not exist")
        return order

    # Helpers --------------------------------------------------------------
    @staticmethod
    def _check_cart_id(cart_id: str) -> None:
        if not cart_id or not _CART_ID.match(cart_id):
            raise ValidationError(
                "invalid_cart_id", "Cart id must be 8-64 letters, digits or dashes"
            )

    def _summary(self, cart_id: str, items: dict, discount_code: str | None = None) -> dict:
        lines = []
        for product_id, quantity in sorted(items.items()):
            product = self.repo.get_product(product_id)
            if product is None:
                continue
            lines.append(
                {
                    "product_id": product_id,
                    "name": product["name"],
                    "unit_price_cents": product["price_cents"],
                    "quantity": quantity,
                    "line_total_cents": product["price_cents"] * quantity,
                }
            )
        subtotal = sum(line["line_total_cents"] for line in lines)

        discount = 0
        code = None
        if discount_code:
            code = str(discount_code).strip().upper()
            rule = DISCOUNT_CODES.get(code)
            if rule is None:
                raise ValidationError("invalid_discount_code", f"Code {code} is not valid")
            if subtotal < rule["min_subtotal_cents"]:
                raise ValidationError(
                    "discount_minimum_not_met",
                    f"Code {code} needs a subtotal of at least "
                    f"${rule['min_subtotal_cents'] / 100:.2f}",
                )
            discount = subtotal * rule["percent"] // 100

        if subtotal == 0 or subtotal >= FREE_SHIPPING_THRESHOLD_CENTS:
            shipping = 0
        else:
            shipping = SHIPPING_FEE_CENTS

        return {
            "cart_id": cart_id,
            "lines": lines,
            "item_count": sum(line["quantity"] for line in lines),
            "subtotal_cents": subtotal,
            "discount_cents": discount,
            "discount_code": code,
            "shipping_cents": shipping,
            "total_cents": subtotal - discount + shipping,
        }
