"""Checkout page (checkout.html): order summary, email, discount, place order."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.ui.pages.base_page import BasePage
from tests.ui.pages.components.totals import Totals

if TYPE_CHECKING:
    from tests.ui.pages.cart_page import CartPage
    from tests.ui.pages.order_confirmation_page import OrderConfirmationPage


class CheckoutPage(BasePage):
    path = "/checkout.html"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.summary_lines = page.get_by_test_id("summary-line")
        self.totals = Totals(page)
        self.form = page.get_by_test_id("checkout-form")
        self.email = page.get_by_test_id("email")
        self.discount_code = page.get_by_test_id("discount-code")
        self.place_order_button = page.get_by_test_id("place-order")
        self.empty_message = page.get_by_test_id("empty-cart")
        self.edit_cart_link = page.get_by_test_id("edit-cart")

    def fill(self, email: str, discount_code: str | None = None) -> CheckoutPage:
        self.email.fill(email)
        if discount_code:
            self.discount_code.fill(discount_code)
        return self

    def place_order(self, email: str, discount_code: str | None = None) -> OrderConfirmationPage:
        """Happy path: submit and land on the confirmation page."""
        from tests.ui.pages.order_confirmation_page import OrderConfirmationPage

        self.fill(email, discount_code)
        self.place_order_button.click()
        return OrderConfirmationPage(self.page, self.base_url).loaded()

    def place_order_expecting_error(
        self, email: str, discount_code: str | None = None
    ) -> CheckoutPage:
        """Unhappy path: submit and stay on this page with an error message."""
        self.fill(email, discount_code)
        with self.page.expect_response(lambda r: r.url.endswith("/checkout")):
            self.place_order_button.click()
        self.wait_until_loaded()
        return self

    def edit_cart(self) -> CartPage:
        from tests.ui.pages.cart_page import CartPage

        self.edit_cart_link.click()
        return CartPage(self.page, self.base_url).loaded()
