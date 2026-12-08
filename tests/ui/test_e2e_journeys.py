"""Full customer journeys across all five pages.

These read like a user story, because every navigation method returns the
page object for the page you land on:

    catalog -> product -> cart -> checkout -> order confirmation
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.support.data import (
    JUMP_ROPE,
    SHIPPING_FEE_CENTS,
    WATER_BOTTLE,
    YOGA_MAT,
    money,
    subtotal_of,
    unique_email,
)
from tests.ui.pages.order_confirmation_page import OrderConfirmationPage

pytestmark = pytest.mark.ui


class TestCustomerJourneys:
    @pytest.mark.smoke
    def test_browse_add_and_buy(self, catalog, api):
        email = unique_email()

        confirmation = (
            catalog.open_product(YOGA_MAT.name)
            .add_to_cart(quantity=1)
            .view_cart()
            .proceed_to_checkout()
            .place_order(email)
        )

        expect(confirmation.confirmation).to_be_visible()
        expect(confirmation.email).to_have_text(email)
        expect(confirmation.lines).to_have_count(1)
        expect(confirmation.totals.shipping).to_have_text(money(SHIPPING_FEE_CENTS))
        expect(confirmation.header.cart_count).to_have_text("0")

        # Hybrid check: what the UI showed is what the backend stored.
        order = api.order(confirmation.order_id.inner_text()).json()
        assert order["email"] == email
        assert order["total_cents"] == YOGA_MAT.price_cents + SHIPPING_FEE_CENTS

    def test_two_products_free_shipping(self, catalog, api):
        items = {YOGA_MAT: 1, JUMP_ROPE: 2}

        product = catalog.open_product(YOGA_MAT.name).add_to_cart(1)
        product = product.back_to_shop().open_product(JUMP_ROPE.name).add_to_cart(2)
        cart = product.go_to_cart()

        expect(cart.lines).to_have_count(2)
        expect(cart.totals.shipping).to_have_text("Free")

        confirmation = cart.proceed_to_checkout().place_order(unique_email())

        expect(confirmation.totals.total).to_have_text(money(subtotal_of(items)))

    def test_buying_reduces_stock(self, catalog, stock_of):
        before = stock_of(WATER_BOTTLE)

        catalog.open_product(WATER_BOTTLE.name).add_to_cart(
            2
        ).view_cart().proceed_to_checkout().place_order(unique_email())

        assert stock_of(WATER_BOTTLE) == before - 2

    def test_continue_shopping_starts_a_new_cart(self, catalog):
        confirmation = (
            catalog.open_product(JUMP_ROPE.name)
            .add_to_cart(1)
            .view_cart()
            .proceed_to_checkout()
            .place_order(unique_email())
        )

        new_catalog = confirmation.continue_shopping()

        expect(new_catalog.header.cart_count).to_have_text("0")

    def test_confirmation_link_can_be_reopened(self, catalog, page, web_url):
        confirmation = (
            catalog.open_product(YOGA_MAT.name)
            .add_to_cart(1)
            .view_cart()
            .proceed_to_checkout()
            .place_order(unique_email())
        )
        order_id = confirmation.order_id.inner_text()

        page.goto("about:blank")
        reopened = OrderConfirmationPage(page, web_url).open_by_id(order_id)

        expect(reopened.order_id).to_have_text(order_id)
