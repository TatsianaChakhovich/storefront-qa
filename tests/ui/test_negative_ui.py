"""Edge cases and failure handling: bad URLs, API errors, slow network, XSS."""

from __future__ import annotations

import json

import pytest
from playwright.sync_api import expect

from tests.support.data import WATER_BOTTLE, YOGA_MAT, unique_email
from tests.ui.pages.catalog_page import CatalogPage
from tests.ui.pages.order_confirmation_page import OrderConfirmationPage
from tests.ui.pages.product_page import ProductPage

pytestmark = pytest.mark.ui

LOAD_ERROR = "Could not load the store. Please try again."


class TestBadUrls:
    @pytest.mark.parametrize("query", ["?id=nope", "?id=", ""], ids=["unknown", "blank", "missing"])
    def test_product_page_not_found(self, page, web_url, query):
        product_page = ProductPage(page, web_url).open(query)
        expect(product_page.not_found).to_be_visible()

    def test_order_page_not_found(self, page, web_url):
        confirmation = OrderConfirmationPage(page, web_url).open_by_id("ord-000000000000")

        expect(confirmation.not_found).to_be_visible()
        expect(confirmation.confirmation).to_be_hidden()

    def test_script_in_url_is_not_executed(self, page, web_url):
        dialogs = []
        page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))

        ProductPage(page, web_url).open("?id=<img src=x onerror=alert(1)>")

        assert dialogs == []


class TestApiFailures:
    def test_catalog_shows_error_when_api_is_down(self, page, web_url):
        page.route("**/api/products", lambda route: route.abort())

        catalog = CatalogPage(page, web_url).open()

        expect(catalog.message).to_have_text(LOAD_ERROR)
        expect(catalog.cards).to_have_count(0)

    def test_checkout_server_error_keeps_user_on_page(self, checkout_page_with):
        checkout = checkout_page_with({WATER_BOTTLE: 1})
        checkout.page.route(
            "**/checkout",
            lambda route: route.fulfill(
                status=500,
                content_type="application/json",
                body=json.dumps({"error": "internal_error", "message": "Something went wrong"}),
            ),
        )

        checkout.place_order_expecting_error(unique_email())

        expect(checkout.message).to_have_text("Something went wrong")
        expect(checkout.place_order_button).to_be_enabled()
        expect(checkout.page).to_have_url(f"{checkout.base_url}{checkout.path}")

    def test_place_order_button_is_disabled_while_waiting(self, checkout_page_with):
        checkout = checkout_page_with({WATER_BOTTLE: 1})

        def slow(route):
            checkout.page.wait_for_timeout(1500)
            route.continue_()

        checkout.page.route("**/checkout", slow)
        checkout.fill(unique_email())
        checkout.place_order_button.click()

        expect(checkout.place_order_button).to_be_disabled()
        checkout.page.wait_for_url("**/order.html*")  # let the slow request finish

    def test_double_click_creates_one_order(self, checkout_page_with):
        checkout = checkout_page_with({YOGA_MAT: 1})
        orders = []
        checkout.page.on(
            "response",
            lambda r: orders.append(r.status) if r.url.endswith("/checkout") else None,
        )

        checkout.fill(unique_email())
        checkout.place_order_button.dblclick()
        checkout.page.wait_for_url("**/order.html*")

        assert orders.count(201) == 1
