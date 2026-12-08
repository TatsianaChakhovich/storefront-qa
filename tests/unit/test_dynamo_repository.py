"""DynamoDB repository tests against moto's in-process AWS mock (no real AWS)."""

from __future__ import annotations

import json
from pathlib import Path

import boto3
import pytest
from moto import mock_aws
from store.repository import DynamoRepository
from store.service import OutOfStockError, StoreService

pytestmark = pytest.mark.unit

TABLE = "storefront-qa-store-test"
CATALOG = json.loads(
    (Path(__file__).resolve().parents[2] / "app/backend/src/store/catalog.json").read_text()
)


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-west-2")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("dynamodb")
        client.create_table(
            TableName=TABLE,
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        # Seed the same way Terraform does.
        for p in CATALOG:
            client.put_item(
                TableName=TABLE,
                Item={
                    "pk": {"S": "PRODUCT"},
                    "sk": {"S": p["id"]},
                    "name": {"S": p["name"]},
                    "description": {"S": p["description"]},
                    "price_cents": {"N": str(p["price_cents"])},
                    "stock": {"N": str(p["stock"])},
                },
            )
        yield StoreService(DynamoRepository(TABLE))


def test_products_load_from_dynamodb(service):
    products = service.list_products()
    assert [p["id"] for p in products] == [p["id"] for p in CATALOG]
    assert all(isinstance(p["price_cents"], int) for p in products)


def test_cart_round_trip(service):
    service.set_item("cart-dynamo-0001", "p-002", 3)
    cart = service.get_cart("cart-dynamo-0001")
    assert cart["lines"][0]["quantity"] == 3
    assert cart["subtotal_cents"] == 6000


def test_checkout_is_atomic_and_decrements_stock(service):
    service.set_item("cart-dynamo-0002", "p-003", 2)
    service.set_item("cart-dynamo-0002", "p-004", 1)
    order = service.checkout("cart-dynamo-0002", "dynamo@example.com")

    assert service.get_product("p-003")["stock"] == 10000 - 2
    assert service.get_product("p-004")["stock"] == 10000 - 1
    assert service.get_order(order["id"])["total_cents"] == order["total_cents"]
    assert service.get_cart("cart-dynamo-0002")["lines"] == []


def test_checkout_rolls_back_when_one_item_is_short(service):
    service.set_item("cart-dynamo-aaaa", "p-005", 3)
    service.set_item("cart-dynamo-bbbb", "p-005", 1)
    service.set_item("cart-dynamo-bbbb", "p-001", 1)
    service.checkout("cart-dynamo-aaaa", "first@example.com")

    with pytest.raises(OutOfStockError):
        service.checkout("cart-dynamo-bbbb", "second@example.com")
    # The yoga mat must not be decremented when the hoodie fails.
    assert service.get_product("p-001")["stock"] == 10000


def test_stale_cart_version_is_rejected(service):
    service.set_item("cart-dynamo-cccc", "p-003", 1)
    items, version = service.repo.get_cart_state("cart-dynamo-cccc")
    service.set_item("cart-dynamo-cccc", "p-003", 2)

    result = service.repo.place_order({"id": "ord-stale"}, items, "cart-dynamo-cccc", version)
    assert result == "cart_changed"
    assert service.get_product("p-003")["stock"] == 10000, "stock must not change"
