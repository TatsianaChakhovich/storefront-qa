"""Load test for the store API, written with Locust.

Start the store first (python app/local_server.py), then:

    locust -f tests/performance/locustfile.py                       # web page on :8089
    locust -f tests/performance/locustfile.py --headless \
        --users 20 --spawn-rate 5 --run-time 30s                    # terminal only

The run fails (exit code 1) if too many requests fail or if they are too slow.
It refuses to run against anything except this computer, because the live site
is throttled and costs money. Set ALLOW_REMOTE_LOAD_TEST=1 to override that.
"""

from __future__ import annotations

import os
import random
import uuid
from urllib.parse import urlsplit

from locust import HttpUser, between, events, task

MAX_FAIL_RATIO = float(os.environ.get("MAX_FAIL_RATIO", "0.01"))  # 1% of requests
MAX_P95_MS = float(os.environ.get("MAX_P95_MS", "500"))
LOCAL_HOSTS = {"localhost", "127.0.0.1", "app"}  # "app" is the docker compose service

# The hoodie (p-005) is left out: it has only 3 in stock.
PRODUCT_IDS = ["p-001", "p-002", "p-003", "p-004"]


@events.test_start.add_listener
def only_test_locally(environment, **_kwargs):
    host = environment.host or StoreShopper.host
    if urlsplit(host).hostname in LOCAL_HOSTS or os.environ.get("ALLOW_REMOTE_LOAD_TEST") == "1":
        return
    print(f"Refusing to load test {host}: it is not a local address.")
    environment.process_exit_code = 2
    environment.runner.quit()


@events.quitting.add_listener
def check_limits(environment, **_kwargs):
    if environment.process_exit_code:
        return
    total = environment.stats.total
    p95 = total.get_response_time_percentile(0.95) or 0
    problems = []
    if total.num_requests == 0:
        problems.append("no requests were sent")
    if total.fail_ratio > MAX_FAIL_RATIO:
        problems.append(f"{total.fail_ratio:.1%} of requests failed (limit {MAX_FAIL_RATIO:.1%})")
    if p95 > MAX_P95_MS:
        problems.append(f"95th percentile was {p95:.0f} ms (limit {MAX_P95_MS:.0f} ms)")
    environment.process_exit_code = 1 if problems else 0
    print("PERFORMANCE FAILED: " + "; ".join(problems) if problems else "PERFORMANCE PASSED")


class StoreShopper(HttpUser):
    """One shopper. Most people browse, some fill a cart, a few buy."""

    host = "http://localhost:8000"
    wait_time = between(0.5, 2)

    def on_start(self):
        self.cart_id = f"perf-{uuid.uuid4()}"

    @task(6)
    def browse_products(self):
        self.client.get("/api/products")

    @task(4)
    def view_product(self):
        self.client.get(f"/api/products/{random.choice(PRODUCT_IDS)}", name="/api/products/[id]")

    @task(3)
    def add_to_cart(self):
        self._add_item(random.choice(PRODUCT_IDS), random.randint(1, 3))

    @task(1)
    def buy(self):
        self._add_item("p-003", 1)
        with self.client.post(
            f"/api/carts/{self.cart_id}/checkout",
            json={"email": "perf@example.com"},
            name="/api/carts/[id]/checkout",
            catch_response=True,
        ) as response:
            # A fast answer is not enough: the order also has to be right.
            if response.status_code != 201:
                response.failure(f"expected 201, got {response.status_code}")
                return
            order = response.json()
            expected = order["subtotal_cents"] - order["discount_cents"] + order["shipping_cents"]
            if order["total_cents"] != expected:
                response.failure("order total is wrong")

    def _add_item(self, product_id: str, quantity: int) -> None:
        self.client.put(
            f"/api/carts/{self.cart_id}/items/{product_id}",
            json={"quantity": quantity},
            name="/api/carts/[id]/items/[id]",
        )
