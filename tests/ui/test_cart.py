"""Cart page: lines, quantities, removal, totals and shipping rules."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.support.data import (
    EXACTLY_FREE_SHIPPING,
    JUMP_ROPE,
    JUST_BELOW_FREE_SHIPPING,
    MAX_QUANTITY,
    SHIPPING_FEE_CENTS,
    WATER_BOTTLE,
    YOGA_MAT,
    expected_shipping,
    money,
    subtotal_of,
)

pytestmark = pytest.mark.ui


class TestCartPage:
    def test_empty_cart_shows_message_and_hides_checkout(self, page, web_url):
        from tests.ui.pages.cart_page import CartPage

        cart = CartPage(page, web_url).open()

        expect(cart.empty_message).to_be_visible()
        expect(cart.checkout_button).to_be_hidden()

    def test_lines_and_totals_match_cart(self, cart_page_with):
        items = {YOGA_MAT: 2, WATER_BOTTLE: 1}
        cart = cart_page_with(items)

        expect(cart.lines).to_have_count(2)
        expect(cart.line(YOGA_MAT.name).total).to_have_text(money(YOGA_MAT.price_cents * 2))
        expect(cart.totals.subtotal).to_have_text(money(subtotal_of(items)))
        expect(cart.header.cart_count).to_have_text("3")

    def test_changing_quantity_updates_totals(self, cart_page_with):
        cart = cart_page_with({JUMP_ROPE: 1})

        cart.set_quantity(JUMP_ROPE.name, 3)

        expect(cart.line(JUMP_ROPE.name).total).to_have_text(money(JUMP_ROPE.price_cents * 3))
        expect(cart.header.cart_count).to_have_text("3")

    def test_quantity_zero_removes_line(self, cart_page_with):
        cart = cart_page_with({JUMP_ROPE: 1, WATER_BOTTLE: 1})

        cart.set_quantity(JUMP_ROPE.name, 0)

        expect(cart.lines).to_have_count(1)
        expect(cart.line(JUMP_ROPE.name).root).to_have_count(0)

    def test_remove_last_item_empties_cart(self, cart_page_with):
        cart = cart_page_with({YOGA_MAT: 1})

        cart.remove(YOGA_MAT.name)

        expect(cart.empty_message).to_be_visible()
        expect(cart.header.cart_count).to_have_text("0")

    def test_quantity_above_max_is_rejected_and_restored(self, cart_page_with):
        cart = cart_page_with({YOGA_MAT: 2})

        cart.set_quantity(YOGA_MAT.name, MAX_QUANTITY + 1)

        expect(cart.message).to_have_text(f"Quantity must be between 0 and {MAX_QUANTITY}")
        expect(cart.line(YOGA_MAT.name).quantity).to_have_value("2")

    @pytest.mark.parametrize(
        "items",
        [JUST_BELOW_FREE_SHIPPING, EXACTLY_FREE_SHIPPING],
        ids=["$49.99_pays_shipping", "$50.00_ships_free"],
    )
    def test_free_shipping_boundary(self, cart_page_with, items):
        cart = cart_page_with(items)
        shipping = expected_shipping(subtotal_of(items))

        expect(cart.totals.shipping).to_have_text("Free" if shipping == 0 else money(shipping))
        expect(cart.totals.total).to_have_text(money(subtotal_of(items) + shipping))

    def test_cart_survives_reload(self, cart_page_with):
        cart = cart_page_with({WATER_BOTTLE: 2})

        cart.reload()

        expect(cart.line(WATER_BOTTLE.name).quantity).to_have_value("2")
        expect(cart.totals.shipping).to_have_text(money(SHIPPING_FEE_CENTS))

    def test_line_name_links_to_product(self, cart_page_with):
        cart = cart_page_with({YOGA_MAT: 1})

        product_page = cart.open_product(YOGA_MAT.name)

        expect(product_page.name).to_have_text(YOGA_MAT.name)
        expect(product_page.in_cart).to_have_text("1")
