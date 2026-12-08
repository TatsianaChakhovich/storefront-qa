"""Product details page (product.html?id=...)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playwright.sync_api import expect

from tests.ui.pages.base_page import BasePage

if TYPE_CHECKING:
    from tests.ui.pages.cart_page import CartPage
    from tests.ui.pages.catalog_page import CatalogPage


class ProductPage(BasePage):
    path = "/product.html"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.name = page.get_by_test_id("product-name")
        self.description = page.get_by_test_id("product-description")
        self.price = page.get_by_test_id("product-price")
        self.stock = page.get_by_test_id("product-stock")
        self.quantity = page.get_by_test_id("quantity")
        self.add_button = page.get_by_test_id("add-to-cart")
        self.in_cart = page.get_by_test_id("in-cart")
        self.added_note = page.get_by_test_id("added-note")
        self.view_cart_link = page.get_by_test_id("view-cart")
        self.back_link = page.get_by_test_id("back-to-shop")
        self.not_found = page.get_by_test_id("not-found")

    def open_by_id(self, product_id: str) -> ProductPage:
        return self.open(f"?id={product_id}")

    def stock_count(self) -> int:
        return int(self.stock.inner_text().split()[0])

    def add_to_cart(self, quantity: int = 1) -> ProductPage:
        """Add and wait for the 'In your cart' count to change."""
        before = int(self.in_cart.inner_text())
        self.quantity.fill(str(quantity))
        self.add_button.click()
        expect(self.in_cart).to_have_text(str(before + quantity))
        return self

    def try_add_to_cart(self, quantity) -> ProductPage:
        """Add when the app is expected to refuse; waits for the request to finish."""
        self.quantity.fill(str(quantity))
        with self.page.expect_response(lambda r: "/items/" in r.url):
            self.add_button.click()
        self.wait_until_loaded()
        return self

    def view_cart(self) -> CartPage:
        from tests.ui.pages.cart_page import CartPage

        self.view_cart_link.click()
        return CartPage(self.page, self.base_url).loaded()

    def back_to_shop(self) -> CatalogPage:
        from tests.ui.pages.catalog_page import CatalogPage

        self.back_link.click()
        return CatalogPage(self.page, self.base_url).loaded()
