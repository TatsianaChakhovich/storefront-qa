"""Serve the storefront's pages from the Lambda package.

Used when the site runs without CloudFront: API Gateway sends every request
to the Lambda, which answers /api/* itself and returns the HTML, CSS and JS
for everything else. The deploy bundles app/frontend into the package as
``frontend/``; STATIC_DIR can point somewhere else (used by the unit tests).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
}

# Only plain file names from one flat folder: no sub-folders, no "..".
_SAFE_NAME = re.compile(r"^[A-Za-z0-9_-]+\.(html|css|js)$")


def static_dir() -> Path:
    configured = os.environ.get("STATIC_DIR")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parent.parent / "frontend"


def find(path: str) -> tuple[str, str] | None:
    """Return (text, content type) for a page path, or None if there is no such file."""
    name = path.lstrip("/") or "index.html"
    if not _SAFE_NAME.match(name):
        return None
    file = static_dir() / name
    if not file.is_file():
        return None
    return file.read_text(encoding="utf-8"), CONTENT_TYPES[file.suffix]
