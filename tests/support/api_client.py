"""Thin API client so tests read like the business flow, not like HTTP plumbing."""

from __future__ import annotations

import requests

TIMEOUT_SECONDS = 15


class StoreApi:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()

    def _call(self, method: str, path: str, **kwargs) -> requests.Response:
        return self.session.request(
            method, f"{self.base_url}{path}", timeout=TIMEOUT_SECONDS, **kwargs
        )

    def health(self):
        return self._call("GET", "/api/health")

    def products(self):
        return self._call("GET", "/api/products")

    def product(self, product_id: str):
        return self._call("GET", f"/api/products/{product_id}")

    def cart(self, cart_id: str):
        return self._call("GET", f"/api/carts/{cart_id}")

    def set_item(self, cart_id: str, product_id: str, quantity):
        return self._call(
            "PUT", f"/api/carts/{cart_id}/items/{product_id}", json={"quantity": quantity}
        )

    def remove_item(self, cart_id: str, product_id: str):
        return self._call("DELETE", f"/api/carts/{cart_id}/items/{product_id}")

    def checkout(self, cart_id: str, email: str | None = "qa@example.com", discount_code=None):
        return self._call(
            "POST",
            f"/api/carts/{cart_id}/checkout",
            json={"email": email, "discountCode": discount_code},
        )

    def order(self, order_id: str):
        return self._call("GET", f"/api/orders/{order_id}")

    def raw(self, method: str, path: str, **kwargs):
        return self._call(method, path, **kwargs)
