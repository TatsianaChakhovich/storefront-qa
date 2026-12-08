"""The full journey on a phone-sized screen."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from tests.support.data import ALL_PRODUCTS, JUMP_ROPE, unique_email

pytestmark = pytest.mark.ui


class TestMobile:
    def test_catalog_fits_screen(self, mobile_catalog):
        expect(mobile_catalog.cards).to_have_count(len(ALL_PRODUCTS))
        width = mobile_catalog.page.evaluate("document.documentElement.scrollWidth")
        assert width <= 375, f"Page scrolls sideways on mobile ({width}px wide)"

    def test_purchase_on_mobile(self, mobile_catalog):
        confirmation = (
            mobile_catalog.open_product(JUMP_ROPE.name)
            .add_to_cart(1)
            .view_cart()
            .proceed_to_checkout()
            .place_order(unique_email())
        )

        expect(confirmation.confirmation).to_be_visible()
