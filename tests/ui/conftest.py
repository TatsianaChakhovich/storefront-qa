"""UI fixtures.

pytest-playwright gives every test a fresh browser context, so each test
starts with empty localStorage and therefore a brand-new cart.
"""

from __future__ import annotations

import pytest

from tests.support.data import Product
from tests.ui.pages.cart_page import CartPage
from tests.ui.pages.catalog_page import CatalogPage
from tests.ui.pages.checkout_page import CheckoutPage
from tests.ui.pages.product_page import ProductPage

MOBILE_VIEWPORT = {"width": 375, "height": 812}


@pytest.fixture
def catalog(page, web_url) -> CatalogPage:
    """The shop's home page, with an empty cart."""
    return CatalogPage(page, web_url).open()


@pytest.fixture
def product_page(page, web_url):
    """Factory: open a product's details page directly.

    product = product_page(YOGA_MAT)
    """

    def _open(product: Product) -> ProductPage:
        return ProductPage(page, web_url).open_by_id(product.id)

    return _open


@pytest.fixture
def use_cart(page, make_cart):
    """Factory: build a cart through the API and make the browser use it.

    Setting up through the API is faster and less flaky than clicking; the
    browser is then used only for what the test is really checking.
    """

    def _use(items: dict[Product, int]) -> str:
        cart_id = make_cart(items)
        # The app reads its cart id from localStorage when a page loads.
        page.add_init_script(f"window.localStorage.setItem('cartId', '{cart_id}');")
        return cart_id

    return _use


@pytest.fixture
def cart_page_with(page, web_url, use_cart):
    """Factory: open the cart page with the given items already in the cart."""

    def _open(items: dict[Product, int]) -> CartPage:
        use_cart(items)
        return CartPage(page, web_url).open()

    return _open


@pytest.fixture
def checkout_page_with(page, web_url, use_cart):
    """Factory: open the checkout page with the given items already in the cart."""

    def _open(items: dict[Product, int]) -> CheckoutPage:
        use_cart(items)
        return CheckoutPage(page, web_url).open()

    return _open


@pytest.fixture
def mobile_catalog(browser, web_url):
    """The shop in a phone-sized browser with touch enabled."""
    context = browser.new_context(viewport=MOBILE_VIEWPORT, is_mobile=True, has_touch=True)
    page = context.new_page()
    yield CatalogPage(page, web_url).open()
    context.close()
