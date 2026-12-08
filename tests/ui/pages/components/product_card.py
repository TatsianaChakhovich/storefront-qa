"""One product card in the catalog grid."""

from __future__ import annotations

from playwright.sync_api import Locator


class ProductCard:
    def __init__(self, root: Locator):
        self.root = root
        self.name = root.get_by_test_id("product-name")
        self.link = root.get_by_test_id("product-link")
        self.price = root.get_by_test_id("product-price")
        self.stock = root.get_by_test_id("product-stock")
