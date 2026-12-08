"""Site header, shown on every page."""

from __future__ import annotations

from playwright.sync_api import Page


class Header:
    def __init__(self, page: Page):
        root = page.get_by_test_id("site-header")
        self.logo = root.get_by_test_id("logo")
        self.shop_link = root.get_by_test_id("nav-shop")
        self.cart_link = root.get_by_test_id("nav-cart")
        self.cart_count = root.get_by_test_id("cart-count")
