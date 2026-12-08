"""Order confirmation page (order.html?id=...)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.ui.pages.base_page import BasePage
from tests.ui.pages.components.totals import Totals

if TYPE_CHECKING:
    from tests.ui.pages.catalog_page import CatalogPage


class OrderConfirmationPage(BasePage):
    path = "/order.html"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.confirmation = page.get_by_test_id("order-confirmation")
        self.order_id = page.get_by_test_id("order-id")
        self.email = page.get_by_test_id("order-email")
        self.lines = page.get_by_test_id("order-line")
        self.totals = Totals(page)
        self.not_found = page.get_by_test_id("not-found")
        self.continue_link = page.get_by_test_id("continue-shopping")

    def open_by_id(self, order_id: str) -> OrderConfirmationPage:
        return self.open(f"?id={order_id}")

    def continue_shopping(self) -> CatalogPage:
        from tests.ui.pages.catalog_page import CatalogPage

        self.continue_link.click()
        return CatalogPage(self.page, self.base_url).loaded()
