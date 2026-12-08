"""Base page: what every page in the store shares (header, opening, waiting)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from playwright.sync_api import Page

from tests.ui.pages.components.header import Header

if TYPE_CHECKING:
    from tests.ui.pages.cart_page import CartPage
    from tests.ui.pages.catalog_page import CatalogPage


class BasePage:
    #: URL path of the page, set by each subclass.
    path = "/"

    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.header = Header(page)
        self.message = page.get_by_test_id("message")

    def open(self, query: str = ""):
        """Navigate straight to this page and wait for its data to load."""
        self.page.goto(f"{self.base_url}{self.path}{query}")
        self.wait_until_loaded()
        return self

    def wait_until_loaded(self) -> None:
        self.page.wait_for_load_state("networkidle")

    def reload(self):
        self.page.reload()
        self.wait_until_loaded()
        return self

    # Navigation shared by all pages: each method returns the page you land on.
    def go_to_shop(self) -> CatalogPage:
        from tests.ui.pages.catalog_page import CatalogPage

        self.header.shop_link.click()
        return CatalogPage(self.page, self.base_url).loaded()

    def go_to_cart(self) -> CartPage:
        from tests.ui.pages.cart_page import CartPage

        self.header.cart_link.click()
        return CartPage(self.page, self.base_url).loaded()

    def loaded(self):
        """Use after navigating by clicking: wait for this page, then return it."""
        self.page.wait_for_url(f"**{self.path.split('?')[0]}*")
        self.wait_until_loaded()
        return self
