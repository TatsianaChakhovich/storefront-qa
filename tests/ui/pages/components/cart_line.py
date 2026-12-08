"""One line on the cart page."""

from __future__ import annotations

from playwright.sync_api import Locator


class CartLine:
    def __init__(self, root: Locator):
        self.root = root
        self.name = root.get_by_test_id("cart-line-name")
        self.quantity = root.get_by_test_id("cart-line-quantity")
        self.total = root.get_by_test_id("cart-line-total")
        self.remove_button = root.get_by_test_id("cart-line-remove")
