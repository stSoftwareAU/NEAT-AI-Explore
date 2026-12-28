"""Local static server for NEAT-AI Explore (standard-library Python only).

Defaults:

- Port: 8000 (also used when the argument is not a port from 1 to 65535)
- Directory: docs/ (the deployed GitHub Pages / PWA output), else SERVE_DIR

Usage:

    python3 helpers/server.py [port] [dir]

Examples:

    python3 helpers/server.py
    python3 helpers/server.py 8000 docs
    python3 helpers/server.py 8000 .
"""

from __future__ import annotations

import functools
import math
import os
import posixpath
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import quote, unquote

REPO_ROOT = Path(__file__).resolve().parent.parent

# A literal table so types never depend on the host's mime files.
CONTENT_TYPES = {
    ".avif": "image/avif",
    ".css": "text/css; charset=UTF-8",
    ".csv": "text/csv; charset=UTF-8",
    ".gif": "image/gif",
    ".gz": "application/gzip",
    ".htm": "text/html; charset=UTF-8",
    ".html": "text/html; charset=UTF-8",
    ".ico": "image/vnd.microsoft.icon",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".js": "text/javascript; charset=UTF-8",
    ".json": "application/json; charset=UTF-8",
    ".map": "application/json; charset=UTF-8",
    ".md": "text/markdown; charset=UTF-8",
    ".mjs": "text/javascript; charset=UTF-8",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".sh": "application/x-sh",
    ".svg": "image/svg+xml",
    ".toml": "application/toml",
    ".ts": "video/mp2t",
    ".txt": "text/plain; charset=UTF-8",
    ".wasm": "application/wasm",
    ".webmanifest": "application/manifest+json; charset=UTF-8",
    ".webp": "image/webp",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".xml": "application/xml",
    ".yaml": "text/yaml; charset=UTF-8",
    ".yml": "text/yaml; charset=UTF-8",
}


def parse_port(raw: Optional[str]) -> int:
    try:
        number = float(raw or "")
    except ValueError:
        return 8000
    if not math.isfinite(number) or not 1 <= number < 65536:
        return 8000
    return int(number)


def resolve_serve_dir(directory: Optional[str]) -> str:
    directory = (directory or "").strip() or "docs"
    return os.path.normpath(f"{REPO_ROOT}/{directory}")


def normalise(url_path: str) -> str:
    """The URL path with dot segments resolved and no leading slash."""
    return posixpath.normpath("/" + url_path).lstrip("/")


def find(root: Path, url_path: str) -> Optional[Path]:
    """The file or directory at a decoded URL path.

    None when it is absent, hidden or outside root.
    """
    if "\\" in url_path or "\0" in url_path:
        return None
    relative = normalise(url_path)
    if any(part.startswith(".") for part in relative.split("/")):
        return None
    try:
        target = (root / relative).resolve(strict=True)
    except (OSError, RuntimeError):  # RuntimeError: symlink loop before 3.13
        return None
    # Checked after resolving, so symlinks leading out are refused.
    if target != root and root not in target.parents:
        return None
    return target if target.is_dir() or target.is_file() else None


def canonical_path(url_path: str, target: Path) -> str:
    """Built from the normalised path, so it can never start with `//`."""
    relative = normalise(url_path)
    slash = "/" if relative and target.is_dir() else ""
    return f"/{relative}{slash}"


class Handler(BaseHTTPRequestHandler):
    def __init__(self, root: Path, *args) -> None:
        self.root = root
        # The base initialiser handles the request, so it must come last.
        super().__init__(*args)

    def do_GET(self) -> None:
        raw, _, query = self.path.partition("?")
        path = unquote(raw)
        target = find(self.root, path)
        if target is None:
            self.not_found(path)
            return
        canonical = canonical_path(path, target)
        if path != canonical:
            self.redirect(canonical, query)
        elif target.is_dir():
            self.serve_index(path, canonical)
        else:
            self.serve(target)

    do_HEAD = do_GET

    def serve_index(self, path: str, directory: str) -> None:
        index = find(self.root, directory + "index.html")
        if index is None or not index.is_file():
            self.not_found(path)
        else:
            self.serve(index)

    def not_found(self, path: str) -> None:
        """Browser navigations get the entry page, as they are loading the app."""
        accept = self.headers.get("Accept", "")
        if self.command == "GET" and "text/html" in accept:
            graph = re.match(r"/graph(/|$)", path)
            entry = "/graph/index.html" if graph else "/index.html"
            target = find(self.root, entry)
            if target is not None and target.is_file():
                self.serve(target)
                return
        self.reply(404, "text/plain;charset=UTF-8", b"Not Found")

    def redirect(self, canonical: str, query: str) -> None:
        location = quote(canonical) + (f"?{query}" if query else "")
        self.send_response(301)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def serve(self, file: Path) -> None:
        content_type = CONTENT_TYPES.get(file.suffix.lower())
        self.reply(200, content_type, file.read_bytes())

    def reply(self, status: int, content_type: Optional[str], body: bytes) -> None:
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def main() -> None:
    args = sys.argv[1:]
    port = parse_port(args[0] if args else None)
    directory = args[1] if len(args) > 1 else os.environ.get("SERVE_DIR")
    serve_dir = resolve_serve_dir(directory)
    handler = functools.partial(Handler, Path(serve_dir).resolve())

    # Bind first, so a taken port fails before anything claims to be serving.
    with ThreadingHTTPServer(("0.0.0.0", port), handler) as server:
        print("Starting NEAT-AI Explore static server")
        print(f"Repo root: {REPO_ROOT}/")
        print(f"Serving:  {serve_dir}")
        print(f"URL:      http://localhost:{port}")
        print("Press Ctrl+C to stop")
        print("", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
