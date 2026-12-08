"""Order totals block, shared by the cart, checkout and confirmation pages."""

from __future__ import annotations

from playwright.sync_api import Page


class Totals:
    def __init__(self, page: Page):
        root = page.get_by_test_id("totals")
        self.subtotal = root.get_by_test_id("subtotal")
        self.discount = root.get_by_test_id("discount")
        self.shipping = root.get_by_test_id("shipping")
        self.total = root.get_by_test_id("total")

    def as_dict(self) -> dict[str, str]:
        return {
            "subtotal": self.subtotal.inner_text(),
            "discount": self.discount.inner_text(),
            "shipping": self.shipping.inner_text(),
            "total": self.total.inner_text(),
        }
