"""Catalog page and product details page."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.support.data import ALL_PRODUCTS, LIMITED_HOODIE, MAX_QUANTITY, YOGA_MAT, money
from tests.ui.pages.catalog_page import CatalogPage
from tests.ui.pages.product_page import ProductPage

pytestmark = pytest.mark.ui


class TestCatalogPage:
    @pytest.mark.smoke
    def test_catalog_shows_all_products(self, page, web_url):
        catalog = CatalogPage(page, web_url).open()

        expect(catalog.cards).to_have_count(len(ALL_PRODUCTS))
        assert catalog.names() == [p.name for p in ALL_PRODUCTS]

    @pytest.mark.parametrize("product", ALL_PRODUCTS, ids=lambda p: p.id)
    def test_product_card_matches_api(self, page, web_url, api, product):
        expected = api.product(product.id).json()
        catalog = CatalogPage(page, web_url).open()

        card = catalog.card(product.name)
        expect(card.price).to_have_text(money(expected["price_cents"]))
        expect(card.stock).to_have_text(f"{expected['stock']} in stock")

    def test_new_visitor_has_empty_cart(self, page, web_url):
        catalog = CatalogPage(page, web_url).open()
        expect(catalog.header.cart_count).to_have_text("0")

    def test_clicking_a_product_opens_its_page(self, page, web_url):
        catalog = CatalogPage(page, web_url).open()

        product_page = catalog.open_product(YOGA_MAT.name)

        expect(product_page.name).to_have_text(YOGA_MAT.name)
        expect(page).to_have_url(f"{web_url}/product.html?id={YOGA_MAT.id}")


class TestProductPage:
    @pytest.mark.parametrize("product", ALL_PRODUCTS, ids=lambda p: p.id)
    def test_details_match_api(self, page, web_url, api, product):
        expected = api.product(product.id).json()
        product_page = ProductPage(page, web_url).open_by_id(product.id)

        expect(product_page.name).to_have_text(expected["name"])
        expect(product_page.description).to_have_text(expected["description"])
        expect(product_page.price).to_have_text(money(expected["price_cents"]))

    def test_add_to_cart_updates_header_and_note(self, page, web_url):
        product_page = ProductPage(page, web_url).open_by_id(YOGA_MAT.id)

        product_page.add_to_cart(quantity=2)

        expect(product_page.in_cart).to_have_text("2")
        expect(product_page.header.cart_count).to_have_text("2")
        expect(product_page.added_note).to_be_visible()

    def test_adding_twice_adds_up(self, page, web_url):
        product_page = ProductPage(page, web_url).open_by_id(YOGA_MAT.id)

        product_page.add_to_cart(1)
        product_page.add_to_cart(3)

        expect(product_page.in_cart).to_have_text("4")

    @pytest.mark.parametrize("quantity", [-1, MAX_QUANTITY + 1], ids=["negative", "above_max"])
    def test_out_of_range_quantity_is_rejected(self, page, web_url, quantity):
        product_page = ProductPage(page, web_url).open_by_id(YOGA_MAT.id)

        product_page.try_add_to_cart(quantity)

        expect(product_page.message).to_have_text(f"Quantity must be between 0 and {MAX_QUANTITY}")
        expect(product_page.in_cart).to_have_text("0")
        expect(product_page.header.cart_count).to_have_text("0")

    def test_quantity_zero_adds_nothing(self, page, web_url):
        product_page = ProductPage(page, web_url).open_by_id(YOGA_MAT.id)

        product_page.try_add_to_cart(0)

        expect(product_page.in_cart).to_have_text("0")
        expect(product_page.header.cart_count).to_have_text("0")

    def test_cannot_add_more_than_stock(self, page, web_url):
        product_page = ProductPage(page, web_url).open_by_id(LIMITED_HOODIE.id)
        stock = product_page.stock_count()

        product_page.try_add_to_cart(stock + 1)

        expect(product_page.message).to_have_text(
            f"Only {stock} of {LIMITED_HOODIE.name} left in stock"
        )
        expect(product_page.in_cart).to_have_text("0")

    def test_unknown_product_shows_not_found(self, page, web_url):
        product_page = ProductPage(page, web_url).open_by_id("p-does-not-exist")
        expect(product_page.not_found).to_be_visible()

    def test_back_link_returns_to_shop(self, page, web_url):
        product_page = ProductPage(page, web_url).open_by_id(YOGA_MAT.id)

        catalog = product_page.back_to_shop()

        expect(catalog.cards.first).to_be_visible()
