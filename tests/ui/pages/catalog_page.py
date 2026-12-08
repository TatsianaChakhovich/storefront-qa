"""Catalog page (index.html): the product grid."""

from __future__ import annotations

import re

from tests.ui.pages.base_page import BasePage
from tests.ui.pages.components.product_card import ProductCard
from tests.ui.pages.product_page import ProductPage


class CatalogPage(BasePage):
    path = "/index.html"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.cards = page.get_by_test_id("product-card")

    def card(self, name: str) -> ProductCard:
        title = self.page.get_by_test_id("product-name").filter(
            has_text=re.compile(rf"^{re.escape(name)}$")
        )
        return ProductCard(self.cards.filter(has=title))

    def names(self) -> list[str]:
        return self.page.get_by_test_id("product-name").all_inner_texts()

    def open_product(self, name: str) -> ProductPage:
        self.card(name).link.click()
        return ProductPage(self.page, self.base_url).loaded()
