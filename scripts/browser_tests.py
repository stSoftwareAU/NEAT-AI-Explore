#!/usr/bin/env python3
"""Run the browser tests in the pinned headless Chromium (#717).

Every `tests/browser/**/*_test.js` file is opened in a page of its own, served
from this repository on a free 127.0.0.1 port. Standard-library Python only.

Usage:

    python3 scripts/browser_tests.py [--timeout SECONDS] [FILE ...]

BROWSER_TESTS_CHROMIUM names another Chromium or Chrome to use, for a host that
the pinned one (`quality/tools.json`) does not run on.

Exits 1 when a case fails, a file does not load, has no cases or does not
report in time, when there are no files, and when Chromium cannot be installed.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import html
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "helpers"))

from server import Handler  # noqa: E402

TESTS = "tests/browser"
PAGE = "/browser-tests/page/"
REPORT = "/browser-tests/report"

PAGE_HTML = """<!doctype html>
<html lang="en-AU">
<meta charset="utf-8">
<title>Browser test</title>
<script type="module" data-file="{file}">
import {{ run }} from "/{tests}/harness.js";
run(document.querySelector("script").dataset.file);
</script>
"""


class Failure(Exception):
    """A run that cannot go on. The message is for the person reading it."""


def find_tests(root: Path) -> list[str]:
    """The test files, as URL paths on the runner's server."""
    found = sorted((root / TESTS).rglob("*_test.js"))
    return ["/" + file.relative_to(root).as_posix() for file in found]


def install_chromium(pins: str | None) -> str:
    """The Chromium to use, downloaded first if it is not here yet."""
    other = os.environ.get("BROWSER_TESTS_CHROMIUM")
    if other:
        if shutil.which(other) is None:
            raise Failure(f"BROWSER_TESTS_CHROMIUM is not a program: {other}")
        return other
    command = [str(REPO_ROOT / "quality" / "install_tool.sh"), "chromium"]
    if pins:
        command.append(pins)
    done = subprocess.run(command, stdout=subprocess.PIPE, text=True, check=False)
    if done.returncode != 0:
        raise Failure(
            "Chromium was not installed. Set BROWSER_TESTS_CHROMIUM to use one"
            " that is already on this host"
        )
    return done.stdout.strip()


class TestHandler(Handler):
    """Serves the repository, the page of each test file and their reports."""

    def __init__(self, root: Path, files: list[str], reports, *args) -> None:
        self.files = files
        self.reports = reports
        super().__init__(root, *args)

    def do_GET(self) -> None:
        if not self.path.startswith(PAGE):
            super().do_GET()
            return
        file = "/" + unquote(self.path[len(PAGE) :])
        page = PAGE_HTML.format(file=html.escape(file), tests=TESTS)
        self.reply(200, "text/html; charset=UTF-8", page.encode())

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        if self.path != REPORT:
            self.reply(404, "text/plain;charset=UTF-8", b"Not Found")
            return
        report = json.loads(body)
        self.reports.put(report)
        following = self.files[self.files.index(report["file"]) + 1 :]
        answer = {"next": page_path(following[0]) if following else None}
        self.reply(200, "application/json", json.dumps(answer).encode())

    def log_message(self, *args) -> None:
        """Say nothing about requests, so a failure is easy to find."""


def page_path(file: str) -> str:
    return PAGE + quote(file.lstrip("/"))


@contextlib.contextmanager
def serve(root: Path, files: list[str], reports) -> Iterator[str]:
    handler = functools.partial(TestHandler, root, files, reports)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()


class Browser:
    """A headless Chromium with a new profile, opened on one page."""

    def __init__(self, chromium: str, url: str) -> None:
        self.directory = tempfile.mkdtemp(prefix="browser-tests-")
        self.log = Path(self.directory, "log")
        command = [
            chromium,
            "--headless",
            # Without a debugging port, the headless shell quits once the page
            # has loaded, before the tests are done.
            "--remote-debugging-port=0",
            f"--user-data-dir={self.directory}/profile",
            "--no-first-run",
            "--disable-background-networking",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            # Ubuntu's runners do not let Chromium build its sandbox. The only
            # code it can load is this repository's: no other host resolves.
            "--no-sandbox",
            "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
            url,
        ]
        with self.log.open("wb") as log:
            # A session of its own, so that stopping it stops its helpers too.
            self.process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )

    def __enter__(self) -> Browser:
        return self

    def __exit__(self, *exc) -> None:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(self.process.pid, signal.SIGKILL)
        self.process.wait()
        shutil.rmtree(self.directory, ignore_errors=True)

    def last_words(self) -> str:
        return self.log.read_text("utf-8", "replace").strip()[-2000:]


def wait_for(file: str, reports, browser: Browser, timeout: float) -> dict:
    """The report of `file`, or one that says why there is none."""
    deadline = time.monotonic() + timeout
    while True:
        # Looked at before the queue, so a report sent just before counts.
        exit_code = browser.process.poll()
        late = time.monotonic() > deadline
        try:
            report = reports.get(timeout=0.05)
        except queue.Empty:
            report = None
        if report is not None and report["file"] == file:
            return report
        if exit_code is not None:
            name = f"Chromium stopped with exit code {exit_code}"
            error = browser.last_words()
        elif late:
            name = f"no report within {timeout:g} seconds"
            error = "A case never finished, or the page did not start."
        else:
            continue
        return {"cases": 0, "failures": [{"name": name, "error": error}]}


def run_files(
    root: Path, files: list[str], chromium: str, timeout: float
) -> Iterator[tuple[str, dict]]:
    """Each file with its report. A file that hangs costs only itself."""
    reports: queue.Queue = queue.Queue()
    waiting = list(files)
    with serve(root, files, reports) as origin:
        while waiting:
            with Browser(chromium, origin + page_path(waiting[0])) as browser:
                while waiting:
                    file = waiting.pop(0)
                    report = wait_for(file, reports, browser, timeout)
                    yield file, report
                    if "file" not in report:
                        break


def problems(report: dict) -> list[dict]:
    if report["failures"] or report["cases"]:
        return report["failures"]
    return [{"name": "no cases found", "error": "Register one with test()."}]


def run(root: Path, files: list[str], chromium: str, timeout: float) -> bool:
    """Runs the files and prints what failed. True when nothing did."""
    if not files:
        raise Failure(f"no cases found: there is no *_test.js file in {root / TESTS}")
    failed = 0
    for file, report in run_files(root, files, chromium, timeout):
        found = problems(report)
        failed += len(found)
        print(f"{'FAILED' if found else 'ok'} {file[1:]} ({report['cases']} cases)")
        for failure in found:
            error = failure["error"].replace("\n", "\n    ")
            print(f"  {failure['name']}\n    {error}", flush=True)
    print(f"{len(files)} files, {failed} failures")
    return not failed


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the browser tests.")
    parser.add_argument("files", nargs="*", help="only these test files")
    parser.add_argument("--timeout", type=float, default=30, help="seconds per file")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="served directory")
    parser.add_argument("--pins", help="pin file, instead of quality/tools.json")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        files = [named(root, file) for file in args.files] or find_tests(root)
        passed = run(root, files, install_chromium(args.pins), args.timeout)
    except Failure as failure:
        print(f"browser_tests: {failure}", file=sys.stderr)
        return 1
    return 0 if passed else 1


def named(root: Path, file: str) -> str:
    """The URL path of a file given on the command line."""
    path = Path(file).resolve()
    if not path.is_file() or root not in path.parents:
        raise Failure(f"no such test file in {root}: {file}")
    return "/" + path.relative_to(root).as_posix()


if __name__ == "__main__":
    sys.exit(main())
