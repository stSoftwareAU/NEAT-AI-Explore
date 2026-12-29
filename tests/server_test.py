"""Behaviour tests for the local static server (`helpers/server.py`, #702).

Each test starts the real server and speaks HTTP to it, covering content
types, containment within the served directory, the entry page fallback,
redirects, HEAD and start-up failure.
"""

import contextlib
import http.client
import os
import re
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"
SERVER_SH = REPO_ROOT / "helpers" / "server.sh"
SERVER_PY = REPO_ROOT / "helpers" / "server.py"
READY_LINE = "Press Ctrl+C to stop"
HTML = {"Accept": "text/html"}

EXPECTED_TYPES = {
    "index.html": "text/html; charset=UTF-8",
    "sw.js": "text/javascript; charset=UTF-8",
    "styles.css": "text/css; charset=UTF-8",
    "tooltips.json": "application/json; charset=UTF-8",
    "manifest.webmanifest": "application/manifest+json; charset=UTF-8",
    "favicon.ico": "image/vnd.microsoft.icon",
    "icons/icon-192x192.png": "image/png",
    "rust-build-cleanup-audit.md": "text/markdown; charset=UTF-8",
    "evidence/_issue_512_shot.ts": "video/mp2t",
}


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextlib.contextmanager
def running(command, **options):
    """Run `command` until the block ends. It starts once the server listens."""
    with subprocess.Popen(
        [str(part) for part in command],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        **options,
    ) as child:
        try:
            printed = []
            for line in child.stdout:
                printed.append(line)
                if line.rstrip("\n") == READY_LINE:
                    break
            else:
                raise AssertionError(
                    f"server stopped before it was ready:\n{''.join(printed)}"
                )
            yield
        finally:
            child.terminate()


@contextlib.contextmanager
def serving(directory):
    """Serve `directory` through the shell script. Gives the port."""
    port = free_port()
    with running(["bash", SERVER_SH, port, directory]):
        yield port


def request(port, target, method="GET", headers=None):
    """Send `target` as it is written, and follow no redirect."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        connection.request(method, target, headers=headers or {})
        response = connection.getresponse()
        # `response.read()` would hide a body sent after HEAD. The server closes
        # each connection, so this reads everything it sent.
        return response.status, response.headers, response.fp.read()
    finally:
        connection.close()


def from_repo_root(path):
    return os.path.relpath(os.path.realpath(path), REPO_ROOT)


class Server(unittest.TestCase):
    def test_sends_the_right_type_and_bytes_for_every_docs_type(self):
        with serving("docs") as port:
            for file, expected in EXPECTED_TYPES.items():
                with self.subTest(file):
                    status, headers, body = request(port, f"/{file}")
                    self.assertEqual(status, 200)
                    self.assertEqual(headers["Content-Type"], expected)
                    self.assertTrue(
                        body == (DOCS / file).read_bytes(), "body differs"
                    )
        covered = {Path(file).suffix for file in EXPECTED_TYPES}
        found = {
            file.suffix.lower() for file in DOCS.rglob("*") if file.is_file()
        }
        self.assertEqual(found - covered, set(), "no content type expectation")

    def test_refuses_paths_outside_the_served_directory(self):
        with serving("docs") as port:
            for target in (
                "/../deno.json",
                "/%2e%2e/deno.json",
                "/..%2fdeno.json",
                "/missing/../../deno.json",
                "/%5c..%5cdeno.json",
                "/index.html%00",
            ):
                with self.subTest(target):
                    status, _, body = request(port, target)
                    self.assertEqual(status, 404)
                    self.assertNotIn(b"minimumDependencyAge", body)
            self.assertEqual(request(port, "/index.html")[0], 200)

    def test_hides_dotfiles_listings_and_symlinks_leading_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp, "root")
            (root / "sub").mkdir(parents=True)
            Path(tmp, "outside").mkdir()
            (root / "index.html").write_text("home", encoding="utf-8")
            (root / "page.txt").write_text("page", encoding="utf-8")
            (root / ".env").write_text("TOPSECRET", encoding="utf-8")
            (root / "sub" / "listed.txt").write_text("listed", encoding="utf-8")
            Path(tmp, "outside", "secret.txt").write_text(
                "TOPSECRET", encoding="utf-8"
            )
            (root / "inside.txt").symlink_to("page.txt")
            (root / "out").symlink_to("../outside")

            with serving(from_repo_root(root)) as port:
                status, _, body = request(port, "/inside.txt")
                self.assertEqual((status, body), (200, b"page"))
                for target in (
                    "/out/secret.txt",
                    "/missing/../out/secret.txt",
                    "/.env",
                    "/sub/",
                ):
                    with self.subTest(target):
                        status, _, body = request(port, target)
                        self.assertEqual(status, 404)
                        self.assertNotIn(b"TOPSECRET", body)
                        self.assertNotIn(b"listed.txt", body)

    def test_falls_back_to_the_entry_page_for_navigations_only(self):
        explorer = (DOCS / "index.html").read_bytes()
        graph = (DOCS / "graph" / "index.html").read_bytes()
        with serving("docs") as port:
            for path, page in (
                ("/graph/nope", graph),
                ("/nope", explorer),
                ("/graphs", explorer),
            ):
                with self.subTest(path):
                    status, _, body = request(port, path, headers=HTML)
                    self.assertEqual(status, 200)
                    self.assertTrue(body == page, "wrong entry page")
                    self.assertEqual(request(port, path)[0], 404)
                    head = request(port, path, "HEAD", HTML)
                    self.assertEqual(head[0], 404, "HEAD")

    def test_answers_a_missing_path_with_a_plain_text_not_found(self):
        with serving("docs") as port:
            for path in ("/nope", "/.env", "/evidence/", "/%zz"):
                for method, expected in (("GET", b"Not Found"), ("HEAD", b"")):
                    with self.subTest(path, method=method):
                        status, headers, body = request(port, path, method)
                        self.assertEqual(status, 404)
                        self.assertEqual(
                            headers["Content-Type"], "text/plain;charset=UTF-8"
                        )
                        self.assertEqual(headers["Content-Length"], "9")
                        self.assertEqual(body, expected)

    def test_redirects_to_the_canonical_path_never_off_site(self):
        with serving("docs") as port:
            status, headers, _ = request(port, "/graph?x=1")
            self.assertEqual((status, headers["Location"]), (301, "/graph/?x=1"))
            _, _, body = request(port, "/graph/")
            self.assertTrue(
                body == (DOCS / "graph" / "index.html").read_bytes(),
                "wrong entry page",
            )
            _, headers, _ = request(port, "//graph")
            self.assertIsNone(re.match(r"\s*//", headers["Location"] or ""))

    def test_answers_head_with_the_length_and_no_body(self):
        size = (DOCS / "index.html").stat().st_size
        with serving("docs") as port:
            status, headers, body = request(port, "/index.html", "HEAD")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Length"], str(size))
        self.assertEqual(body, b"")

    def test_fails_loud_when_the_port_is_taken(self):
        with socket.socket() as listener:
            listener.bind(("0.0.0.0", 0))
            listener.listen()
            done = subprocess.run(
                [sys.executable, SERVER_PY, str(listener.getsockname()[1])],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=60,
                check=False,
            )
        self.assertNotEqual(done.returncode, 0)
        self.assertRegex(done.stderr, re.compile("in use", re.IGNORECASE))

    def test_takes_the_directory_from_serve_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "index.html").write_text("from SERVE_DIR", encoding="utf-8")
            port = free_port()
            env = {**os.environ, "SERVE_DIR": from_repo_root(tmp)}
            with running([sys.executable, SERVER_PY, port], env=env):
                _, _, body = request(port, "/index.html")
        self.assertEqual(body, b"from SERVE_DIR")


if __name__ == "__main__":
    unittest.main()
