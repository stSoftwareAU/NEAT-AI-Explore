"""Inject a build ID into the deployed docs/ app shell.

Why:
- GitHub Pages + Service Worker caching can leave users on stale assets.
- We want cache busting to be automatic on every deploy, without needing to
  manually bump versions or tell users to clear cache.

How:
- Source files contain the placeholder `__BUILD_ID__`.
- This script replaces it with a provided build ID (usually a short git SHA)
  in every entry HTML, the Service Worker, and the per-page boot.js scripts
  that were extracted from inline <script> blocks for the Content-Security-
  Policy in Issue #218.

Usage (from repo root):
  python3 ./scripts/inject_build_id.py <buildId>
"""

import sys
from pathlib import Path

PLACEHOLDER = b"__BUILD_ID__"

FILES = [
    "./docs/index.html",
    "./docs/boot.js",
    "./docs/graph/index.html",
    "./docs/graph/boot.js",
    "./docs/dag/index.html",
    "./docs/dag/boot.js",
    "./docs/subgraph/index.html",
    "./docs/subgraph/boot.js",
    "./docs/starfield/index.html",
    "./docs/starfield/boot.js",
    "./docs/compare/index.html",
    "./docs/compare/boot.js",
    "./docs/sankey/index.html",
    "./docs/sankey/boot.js",
    "./docs/sw.js",
]


def main(argv):
    build_id = argv[0].strip() if argv else ""
    if not build_id:
        print("Usage: inject_build_id.py <buildId>", file=sys.stderr)
        return 2

    for path in FILES:
        # Bytes: text mode would rewrite line endings, and only the id may change.
        before = Path(path).read_bytes()
        if PLACEHOLDER not in before:
            print(
                f"Expected {path} to contain __BUILD_ID__ placeholder",
                file=sys.stderr,
            )
            return 1
        Path(path).write_bytes(before.replace(PLACEHOLDER, build_id.encode()))

    print(f"Injected build ID '{build_id}' into docs app shell")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
