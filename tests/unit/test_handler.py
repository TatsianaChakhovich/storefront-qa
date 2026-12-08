"""Unit tests for request routing and error mapping in the Lambda handler."""

from __future__ import annotations

import json

import pytest
from store import handler as handler_module
from store.repository import InMemoryRepository
from store.service import StoreService

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def fresh_service(monkeypatch):
    monkeypatch.setattr(handler_module, "_service", StoreService(InMemoryRepository()))


def call(method: str, path: str, body=None):
    event = {
        "rawPath": path,
        "requestContext": {"http": {"method": method}},
        "body": body if isinstance(body, str) or body is None else json.dumps(body),
    }
    response = handler_module.handler(event, None)
    payload = json.loads(response["body"]) if response["body"] else None
    return response["statusCode"], payload, response["headers"]


def test_health():
    status, payload, headers = call("GET", "/api/health")
    assert status == 200
    assert payload == {"status": "ok"}
    assert headers["Access-Control-Allow-Origin"] == "*"


def test_unknown_route_is_404():
    status, payload, _ = call("GET", "/api/nope")
    assert status == 404
    assert payload["error"] == "route_not_found"


def test_invalid_json_is_400():
    status, payload, _ = call("PUT", "/api/carts/cart-12345678/items/p-001", "{not json")
    assert status == 400
    assert payload["error"] == "invalid_json"


def test_non_object_body_is_400():
    status, payload, _ = call("PUT", "/api/carts/cart-12345678/items/p-001", "[1, 2]")
    assert status == 400
    assert payload["error"] == "invalid_body"


def test_preflight_returns_204():
    status, payload, _ = call("OPTIONS", "/api/products")
    assert status == 204
    assert payload is None


def test_unexpected_error_is_500_without_leaking_details(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("database password is hunter2")

    monkeypatch.setattr(handler_module._service, "list_products", boom)
    status, payload, _ = call("GET", "/api/products")
    assert status == 500
    assert "hunter2" not in json.dumps(payload)
