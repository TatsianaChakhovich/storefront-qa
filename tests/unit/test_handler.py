"""Unit tests for request routing and error mapping in the Lambda handler."""

from __future__ import annotations

import json
from pathlib import Path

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


# --- Pages served by the Lambda (deploys without CloudFront) ------------------

FRONTEND = Path(__file__).resolve().parents[2] / "app" / "frontend"


@pytest.fixture
def pages(monkeypatch):
    monkeypatch.setenv("STATIC_DIR", str(FRONTEND))


def call_raw(method: str, path: str):
    event = {"rawPath": path, "requestContext": {"http": {"method": method}}}
    return handler_module.handler(event, None)


@pytest.mark.parametrize("path", ["/", "/index.html"])
def test_root_serves_catalog_page(pages, path):
    response = call_raw("GET", path)

    assert response["statusCode"] == 200
    assert response["headers"]["Content-Type"].startswith("text/html")
    assert 'data-page="catalog"' in response["body"]


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/cart.html", "text/html"),
        ("/app.js", "application/javascript"),
        ("/styles.css", "text/css"),
    ],
)
def test_static_files_have_right_content_type(pages, path, content_type):
    response = call_raw("GET", path)

    assert response["statusCode"] == 200
    assert response["headers"]["Content-Type"].startswith(content_type)


@pytest.mark.parametrize("path", ["/../pyproject.toml", "/nope.html", "/secrets.txt", "/a/b.html"])
def test_unknown_or_unsafe_paths_are_not_served(pages, path):
    response = call_raw("GET", path)

    assert response["statusCode"] == 404
    assert json.loads(response["body"])["error"] == "route_not_found"


def test_api_routes_still_return_json(pages):
    status, payload, headers = call("GET", "/api/health")

    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert payload == {"status": "ok"}


def test_pages_are_not_served_without_a_static_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("STATIC_DIR", str(tmp_path))

    assert call_raw("GET", "/index.html")["statusCode"] == 404
