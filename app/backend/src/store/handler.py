"""AWS Lambda entry point (API Gateway HTTP API, payload format 2.0)."""

from __future__ import annotations

import base64
import json
import logging
import re
import time

from . import static_site
from .repository import make_repository
from .service import StoreError, StoreService

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_service: StoreService | None = None

ROUTES = [
    ("GET", re.compile(r"^/api/health$"), "health"),
    ("GET", re.compile(r"^/api/products$"), "list_products"),
    ("GET", re.compile(r"^/api/products/(?P<product_id>[^/]+)$"), "get_product"),
    ("GET", re.compile(r"^/api/carts/(?P<cart_id>[^/]+)$"), "get_cart"),
    ("PUT", re.compile(r"^/api/carts/(?P<cart_id>[^/]+)/items/(?P<product_id>[^/]+)$"), "set_item"),
    (
        "DELETE",
        re.compile(r"^/api/carts/(?P<cart_id>[^/]+)/items/(?P<product_id>[^/]+)$"),
        "remove_item",
    ),
    ("POST", re.compile(r"^/api/carts/(?P<cart_id>[^/]+)/checkout$"), "checkout"),
    ("GET", re.compile(r"^/api/orders/(?P<order_id>[^/]+)$"), "get_order"),
]

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET,PUT,POST,DELETE,OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
}


def get_service() -> StoreService:
    global _service
    if _service is None:
        _service = StoreService(make_repository())
    return _service


def _response(status: int, payload) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", **CORS_HEADERS},
        "body": "" if payload is None else json.dumps(payload),
    }


def _parse_body(event: dict) -> dict:
    raw = event.get("body")
    if not raw:
        return {}
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    body = json.loads(raw)
    if not isinstance(body, dict):
        raise StoreError("invalid_body", "Request body must be a JSON object")
    return body


def _dispatch(method: str, path: str, event: dict):
    service = get_service()
    for route_method, pattern, action in ROUTES:
        match = pattern.match(path)
        if not match or route_method != method:
            continue
        p = match.groupdict()
        if action == "health":
            return 200, {"status": "ok"}
        if action == "list_products":
            return 200, {"products": service.list_products()}
        if action == "get_product":
            return 200, service.get_product(p["product_id"])
        if action == "get_cart":
            return 200, service.get_cart(p["cart_id"])
        if action == "set_item":
            body = _parse_body(event)
            return 200, service.set_item(p["cart_id"], p["product_id"], body.get("quantity"))
        if action == "remove_item":
            return 200, service.remove_item(p["cart_id"], p["product_id"])
        if action == "checkout":
            body = _parse_body(event)
            order = service.checkout(p["cart_id"], body.get("email"), body.get("discountCode"))
            return 201, order
        if action == "get_order":
            return 200, service.get_order(p["order_id"])
    return 404, {"error": "route_not_found", "message": f"No route for {method} {path}"}


def handler(event, context):
    started = time.perf_counter()
    http = event.get("requestContext", {}).get("http", {})
    method = http.get("method", "GET")
    path = event.get("rawPath", "/")

    page = None
    if method in ("GET", "HEAD") and not path.startswith("/api/"):
        page = static_site.find(path)

    if page is not None:
        status, payload = 200, None
    elif method == "OPTIONS":
        status, payload = 204, None
    else:
        try:
            status, payload = _dispatch(method, path, event)
        except json.JSONDecodeError:
            status, payload = 400, {"error": "invalid_json", "message": "Body is not valid JSON"}
        except StoreError as err:
            status, payload = err.status, {"error": err.code, "message": err.message}
        except Exception:  # noqa: BLE001 - last-resort handler, logged below
            logger.exception("Unhandled error")
            status, payload = 500, {"error": "internal_error", "message": "Something went wrong"}

    # One structured log line per request, easy to query in CloudWatch Logs Insights.
    logger.info(
        json.dumps(
            {
                "event": "request",
                "method": method,
                "path": path,
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                "request_id": getattr(context, "aws_request_id", None),
            }
        )
    )
    if page is not None:
        text, content_type = page
        return {
            "statusCode": 200,
            "headers": {"Content-Type": content_type, "Cache-Control": "no-cache"},
            "body": text,
        }
    return _response(status, payload)
