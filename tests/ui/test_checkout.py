"""Checkout page: summary, validation, discounts and placing orders."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.support.data import (
    DISCOUNT_CODE,
    FOAM_ROLLER,
    JUST_BELOW_FREE_SHIPPING,
    WATER_BOTTLE,
    YOGA_MAT,
    money,
    subtotal_of,
    unique_email,
)
from tests.ui.pages.checkout_page import CheckoutPage

pytestmark = pytest.mark.ui


class TestCheckoutPage:
    def test_summary_matches_cart(self, checkout_page_with):
        items = {YOGA_MAT: 1, WATER_BOTTLE: 2}
        checkout = checkout_page_with(items)

        expect(checkout.summary_lines).to_have_count(2)
        expect(checkout.totals.subtotal).to_have_text(money(subtotal_of(items)))

    def test_empty_cart_hides_form(self, page, web_url):
        checkout = CheckoutPage(page, web_url).open()

        expect(checkout.empty_message).to_be_visible()
        expect(checkout.form).to_be_hidden()

    @pytest.mark.parametrize(
        "email",
        ["", "not-an-email", "a@b", "spaces in@example.com"],
        ids=["blank", "no_at", "no_domain_dot", "has_space"],
    )
    def test_invalid_email_is_rejected(self, checkout_page_with, email):
        checkout = checkout_page_with({WATER_BOTTLE: 1})

        checkout.place_order_expecting_error(email)

        expect(checkout.message).to_have_text("A valid email is required")
        expect(checkout.place_order_button).to_be_enabled()

    def test_unknown_discount_code_is_rejected(self, checkout_page_with):
        checkout = checkout_page_with({FOAM_ROLLER: 2})

        checkout.place_order_expecting_error(unique_email(), "BOGUS")

        expect(checkout.message).to_have_text("Code BOGUS is not valid")

    def test_discount_below_minimum_is_rejected(self, checkout_page_with):
        checkout = checkout_page_with(JUST_BELOW_FREE_SHIPPING)

        checkout.place_order_expecting_error(unique_email(), DISCOUNT_CODE)

        expect(checkout.message).to_have_text(
            f"Code {DISCOUNT_CODE} needs a subtotal of at least $50.00"
        )

    def test_order_with_discount(self, checkout_page_with):
        items = {FOAM_ROLLER: 2}
        subtotal = subtotal_of(items)
        checkout = checkout_page_with(items)

        # Lower-case with spaces: the code is trimmed and upper-cased.
        confirmation = checkout.place_order(unique_email(), f"  {DISCOUNT_CODE.lower()} ")

        expect(confirmation.totals.discount).to_have_text(money(subtotal // 10))
        expect(confirmation.totals.total).to_have_text(money(subtotal - subtotal // 10))

    def test_edit_cart_link_goes_back(self, checkout_page_with):
        checkout = checkout_page_with({YOGA_MAT: 1})

        cart = checkout.edit_cart()

        expect(cart.lines).to_have_count(1)
