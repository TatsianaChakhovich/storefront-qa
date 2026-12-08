"""Storage. In-memory for local runs and unit tests, DynamoDB on AWS."""

from __future__ import annotations

import copy
import os
import threading
import time
from decimal import Decimal

from .catalog import SEED_PRODUCTS

CART_TTL_SECONDS = 7 * 24 * 3600


class InMemoryRepository:
    def __init__(self, products: list[dict] | None = None):
        seed = products if products is not None else SEED_PRODUCTS
        self._products = {p["id"]: copy.deepcopy(p) for p in seed}
        self._carts: dict[str, dict] = {}  # cart_id -> {"items": {...}, "version": n}
        self._orders: dict[str, dict] = {}
        self._lock = threading.Lock()

    def list_products(self) -> list[dict]:
        return [copy.deepcopy(p) for p in self._products.values()]

    def get_product(self, product_id: str) -> dict | None:
        product = self._products.get(product_id)
        return copy.deepcopy(product) if product else None

    def get_cart(self, cart_id: str) -> dict:
        return self.get_cart_state(cart_id)[0]

    def get_cart_state(self, cart_id: str) -> tuple[dict, int]:
        cart = self._carts.get(cart_id, {"items": {}, "version": 0})
        return dict(cart["items"]), cart["version"]

    def save_cart(self, cart_id: str, items: dict) -> None:
        with self._lock:
            version = self._carts.get(cart_id, {"version": 0})["version"]
            self._carts[cart_id] = {"items": dict(items), "version": version + 1}

    def place_order(self, order: dict, items: dict, cart_id: str, cart_version: int) -> str:
        """All or nothing: check the cart is unchanged, decrement stock, save the
        order and empty the cart. Returns "ok", "out_of_stock" or "cart_changed"."""
        with self._lock:
            current = self._carts.get(cart_id, {"version": 0})["version"]
            if current != cart_version:
                return "cart_changed"
            for product_id, quantity in items.items():
                if self._products[product_id]["stock"] < quantity:
                    return "out_of_stock"
            for product_id, quantity in items.items():
                self._products[product_id]["stock"] -= quantity
            self._orders[order["id"]] = copy.deepcopy(order)
            self._carts[cart_id] = {"items": {}, "version": cart_version + 1}
            return "ok"

    def get_order(self, order_id: str) -> dict | None:
        order = self._orders.get(order_id)
        return copy.deepcopy(order) if order else None


def _to_python(value):
    """Convert DynamoDB Decimals back to ints/floats."""
    if isinstance(value, list):
        return [_to_python(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_python(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value == int(value) else float(value)
    return value


def _to_dynamo(value):
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items()}
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    return value


class DynamoRepository:
    """Single-table design.

    PK         SK         item
    PRODUCT    <id>       name, description, price_cents, stock
    CART#<id>  CART       items {product_id: qty}, version, expires_at (TTL)
    ORDER#<id> ORDER      order fields
    """

    def __init__(self, table_name: str):
        import boto3  # available in the Lambda runtime

        self.table = boto3.resource("dynamodb").Table(table_name)
        self.client = self.table.meta.client
        self.table_name = table_name

    def list_products(self) -> list[dict]:
        from boto3.dynamodb.conditions import Key

        response = self.table.query(KeyConditionExpression=Key("pk").eq("PRODUCT"))
        return [self._product(item) for item in response.get("Items", [])]

    def get_product(self, product_id: str) -> dict | None:
        item = self.table.get_item(Key={"pk": "PRODUCT", "sk": product_id}).get("Item")
        return self._product(item) if item else None

    def get_cart(self, cart_id: str) -> dict:
        return self.get_cart_state(cart_id)[0]

    def get_cart_state(self, cart_id: str) -> tuple[dict, int]:
        item = self.table.get_item(Key={"pk": f"CART#{cart_id}", "sk": "CART"}).get("Item")
        if not item:
            return {}, 0
        item = _to_python(item)
        return item.get("items", {}), item.get("version", 0)

    def save_cart(self, cart_id: str, items: dict) -> None:
        self.table.update_item(
            Key={"pk": f"CART#{cart_id}", "sk": "CART"},
            UpdateExpression="SET #items = :items, expires_at = :exp ADD #version :one",
            ExpressionAttributeNames={"#items": "items", "#version": "version"},
            ExpressionAttributeValues={
                ":items": _to_dynamo(items),
                ":exp": int(time.time()) + CART_TTL_SECONDS,
                ":one": 1,
            },
        )

    def place_order(self, order: dict, items: dict, cart_id: str, cart_version: int) -> str:
        transact = [
            {
                "Update": {
                    "TableName": self.table_name,
                    "Key": {"pk": "PRODUCT", "sk": product_id},
                    "UpdateExpression": "SET stock = stock - :q",
                    "ConditionExpression": "stock >= :q",
                    "ExpressionAttributeValues": {":q": Decimal(quantity)},
                }
            }
            for product_id, quantity in items.items()
        ]
        transact.append(
            {
                "Put": {
                    "TableName": self.table_name,
                    "Item": {"pk": f"ORDER#{order['id']}", "sk": "ORDER", **_to_dynamo(order)},
                }
            }
        )
        # Empty the cart in the same transaction, only if nobody changed or
        # checked it out since we read it. This blocks duplicate orders.
        transact.append(
            {
                "Update": {
                    "TableName": self.table_name,
                    "Key": {"pk": f"CART#{cart_id}", "sk": "CART"},
                    "UpdateExpression": "SET #items = :empty ADD #version :one",
                    "ConditionExpression": "#version = :expected",
                    "ExpressionAttributeNames": {"#items": "items", "#version": "version"},
                    "ExpressionAttributeValues": {
                        ":empty": {},
                        ":one": 1,
                        ":expected": cart_version,
                    },
                }
            }
        )
        try:
            self.client.transact_write_items(TransactItems=transact)
            return "ok"
        except self.client.exceptions.TransactionCanceledException as err:
            reasons = err.response.get("CancellationReasons", [])
            if reasons and reasons[-1].get("Code") == "ConditionalCheckFailed":
                return "cart_changed"
            return "out_of_stock"

    def get_order(self, order_id: str) -> dict | None:
        item = self.table.get_item(Key={"pk": f"ORDER#{order_id}", "sk": "ORDER"}).get("Item")
        if not item:
            return None
        order = _to_python(item)
        order.pop("pk", None)
        order.pop("sk", None)
        return order

    @staticmethod
    def _product(item: dict) -> dict:
        item = _to_python(item)
        return {
            "id": item["sk"],
            "name": item["name"],
            "description": item.get("description", ""),
            "price_cents": item["price_cents"],
            "stock": item["stock"],
        }


def make_repository():
    table_name = os.environ.get("TABLE_NAME")
    return DynamoRepository(table_name) if table_name else InMemoryRepository()
