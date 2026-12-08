"""Cart page (cart.html): edit quantities, see totals, go to checkout."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playwright.sync_api import expect

from tests.ui.pages.base_page import BasePage
from tests.ui.pages.components.cart_line import CartLine
from tests.ui.pages.components.totals import Totals

if TYPE_CHECKING:
    from tests.ui.pages.checkout_page import CheckoutPage
    from tests.ui.pages.product_page import ProductPage


class CartPage(BasePage):
    path = "/cart.html"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.lines = page.get_by_test_id("cart-line")
        self.empty_message = page.get_by_test_id("empty-cart")
        self.checkout_button = page.get_by_test_id("go-to-checkout")
        self.totals = Totals(page)

    def line(self, name: str) -> CartLine:
        title = self.page.get_by_test_id("cart-line-name").get_by_text(name, exact=True)
        return CartLine(self.lines.filter(has=title))

    def set_quantity(self, name: str, quantity: int) -> CartPage:
        field = self.line(name).quantity
        with self.page.expect_response(lambda r: "/items/" in r.url and r.request.method == "PUT"):
            field.fill(str(quantity))
            field.press("Tab")
        self.wait_until_loaded()
        return self

    def remove(self, name: str) -> CartPage:
        self.line(name).remove_button.click()
        expect(self.line(name).root).to_have_count(0)
        return self

    def open_product(self, name: str) -> ProductPage:
        from tests.ui.pages.product_page import ProductPage

        self.line(name).name.click()
        return ProductPage(self.page, self.base_url).loaded()

    def proceed_to_checkout(self) -> CheckoutPage:
        from tests.ui.pages.checkout_page import CheckoutPage

        self.checkout_button.click()
        return CheckoutPage(self.page, self.base_url).loaded()
