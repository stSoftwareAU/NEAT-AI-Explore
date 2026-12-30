#!/usr/bin/env python3
"""Take the README and manifest screenshots in the pinned Chromium (#734).

Standard-library Python only. It writes the ten files of VISITS to
docs/screenshots/. The app loads the public example snapshot, so this needs
the network.

Usage:

    python3 scripts/capture_screenshots.py

BROWSER_TESTS_CHROMIUM names another Chromium or Chrome to use, for a host that
the pinned one (`quality/tools.json`) does not run on.
"""

from __future__ import annotations

import base64
import contextlib
import fcntl
import functools
import json
import os
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_ROOT / "helpers"), str(REPO_ROOT / "scripts")]

from browser_tests import Failure, install_chromium  # noqa: E402
from server import Handler  # noqa: E402

DOCS = REPO_ROOT / "docs"

# Named here, so the README's pictures stay the same if the app's default moves.
SNAPSHOT_URL = "https://stsoftwareau.github.io/NEAT-AI-Snapshot/snapshot.json.gz"

APP = "?snapshotUrl=" + quote(SNAPSHOT_URL, safe="")
GRAPH = "graph/"

# The app says that it is ready by giving #status one of these classes.
READY = """(() => {
  const status = document.getElementById("status");
  return !!status && (status.classList.contains("ok") ||
    status.classList.contains("warn"));
})()"""

OVERFLOWS = """document.documentElement.scrollWidth >
  document.documentElement.clientWidth + 2"""


class Page:
    """One tab, driven over the DevTools protocol."""

    def __init__(self, chromium: Chromium, session: str) -> None:
        self.chromium = chromium
        self.session = session

    def call(self, method: str, **params) -> dict:
        return self.chromium.call(method, params, self.session)

    def evaluate(self, expression: str):
        """The value of a JavaScript expression, which must fit in JSON."""
        answer = self.call(
            "Runtime.evaluate", expression=expression, returnByValue=True
        )
        if "exceptionDetails" in answer:
            raise Failure(f"JavaScript failed: {answer['exceptionDetails']}")
        return answer["result"].get("value")

    def go_to(self, url: str) -> None:
        answer = self.call("Page.navigate", url=url)
        if answer.get("errorText"):
            raise Failure(f"{url} did not load: {answer['errorText']}")

    def wait_for(self, expression: str, what: str, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while not self.evaluate(expression):
            if time.monotonic() > deadline:
                raise Failure(f"{what}: not there after {timeout:g} seconds")
            time.sleep(0.05)

    def mouse(self, kind: str, x: float, y: float, held: bool = False) -> None:
        self.call(
            "Input.dispatchMouseEvent",
            type=kind,
            x=x,
            y=y,
            button="left" if held or kind != "mouseMoved" else "none",
            buttons=1 if held else 0,
            clickCount=0 if kind == "mouseMoved" else 1,
        )

    def click_at(self, x: float, y: float) -> None:
        self.mouse("mouseMoved", x, y)
        self.mouse("mousePressed", x, y, held=True)
        self.mouse("mouseReleased", x, y)

    def click(self, selector: str) -> None:
        """Clicks the middle of the first match, once it is on the page."""
        element = f"document.querySelector({json.dumps(selector)})"
        self.wait_for(f"!!{element}?.getClientRects().length", selector, 30)
        x, y = self.evaluate(
            f"""(() => {{
              const element = {element};
              element.scrollIntoView({{ block: "center", behavior: "instant" }});
              const box = element.getBoundingClientRect();
              return [box.x + box.width / 2, box.y + box.height / 2];
            }})()"""
        )
        self.click_at(x, y)

    def drag(self, start: tuple, end: tuple) -> None:
        self.mouse("mouseMoved", *start)
        self.mouse("mousePressed", *start, held=True)
        self.mouse("mouseMoved", *end, held=True)
        self.mouse("mouseReleased", *end)

    def screenshot(self, file: Path) -> None:
        """Saves the whole page, not only the part in view, as a PNG."""
        size = self.call("Page.getLayoutMetrics")["cssContentSize"]
        answer = self.call(
            "Page.captureScreenshot",
            format="png",
            captureBeyondViewport=True,
            clip={**size, "x": 0, "y": 0, "scale": 1},
        )
        file.write_bytes(base64.b64decode(answer["data"]))


class Chromium:
    """A headless Chromium with a new profile.

    It is driven over two pipes, one JSON message at a time, each ending in a
    zero byte. That needs no WebSocket client, which Python does not have.
    """

    def __init__(self, program: str, timeout: float = 60) -> None:
        self.timeout = timeout
        self.last_id = 0
        self.unread = b""
        self.directory = tempfile.TemporaryDirectory(prefix="screenshots-")
        self.log = Path(self.directory.name, "log")
        # Chromium reads its orders from descriptor 3 and answers on 4. Above
        # 9, neither end can be one of those before the shell has moved it.
        orders, self.orders = (above_nine(end) for end in os.pipe())
        self.answers, answers = (above_nine(end) for end in os.pipe())
        command = [
            program,
            "--headless",
            "--remote-debugging-pipe",
            f"--user-data-dir={self.directory.name}/profile",
            "--no-first-run",
            "--disable-background-networking",
            "--disable-dev-shm-usage",
            "--enable-unsafe-swiftshader",
            "--force-color-profile=srgb",
            "--hide-scrollbars",
            # Ubuntu does not let a downloaded Chromium build its sandbox. The
            # only code it loads is this repository's. The snapshot is data.
            "--no-sandbox",
            "about:blank",
        ]
        with self.log.open("wb") as log:
            # A session of its own, so that stopping it stops its helpers too.
            self.process = subprocess.Popen(
                ["bash", "-c", f'exec "$0" "$@" 3<&{orders} 4>&{answers}'] + command,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                pass_fds=(orders, answers),
                start_new_session=True,
            )
        os.close(orders)
        os.close(answers)

    def __enter__(self) -> Chromium:
        return self

    def __exit__(self, *exc) -> None:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(self.process.pid, signal.SIGKILL)
        self.process.wait()
        os.close(self.orders)
        os.close(self.answers)
        # A helper that is still going down can add a file while this deletes.
        with contextlib.suppress(OSError):
            self.directory.cleanup()

    def call(self, method: str, params: dict, session: str = "") -> dict:
        """Sends one order and returns the answer to it."""
        self.last_id += 1
        order = {"id": self.last_id, "method": method, "params": params}
        if session:
            order["sessionId"] = session
        unsent = json.dumps(order).encode() + b"\0"
        try:
            while unsent:
                unsent = unsent[os.write(self.orders, unsent) :]
        except BrokenPipeError:
            raise self.stopped() from None
        deadline = time.monotonic() + self.timeout
        while True:
            answer = self.read(method, deadline)
            # Anything else is an event, or an answer that came too late.
            if answer.get("id") != self.last_id:
                continue
            if "error" in answer:
                raise Failure(f"{method} failed: {answer['error']['message']}")
            return answer["result"]

    def read(self, method: str, deadline: float) -> dict:
        while b"\0" not in self.unread:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.answers], [], [], left)[0]:
                raise Failure(f"{method}: no answer in {self.timeout:g} seconds")
            read = os.read(self.answers, 1 << 20)
            if not read:
                raise self.stopped()
            self.unread += read
        message, _, self.unread = self.unread.partition(b"\0")
        return json.loads(message)

    def stopped(self) -> Failure:
        words = self.log.read_text("utf-8", "replace").strip()[-2000:]
        return Failure(f"Chromium stopped. Its last words:\n{words}")

    @contextlib.contextmanager
    def page(self, device: Device) -> Iterator[Page]:
        """A tab with its own storage, set up as `device`."""
        context = self.call("Target.createBrowserContext", {})["browserContextId"]
        target = self.call(
            "Target.createTarget",
            {"url": "about:blank", "browserContextId": context},
        )["targetId"]
        session = self.call(
            "Target.attachToTarget", {"targetId": target, "flatten": True}
        )["sessionId"]
        page = Page(self, session)
        page.call(
            "Emulation.setDeviceMetricsOverride",
            width=device.width,
            height=device.height,
            deviceScaleFactor=device.scale,
            mobile=device.mobile,
        )
        page.call("Emulation.setTouchEmulationEnabled", enabled=device.mobile)
        if device.user_agent:
            page.call("Emulation.setUserAgentOverride", userAgent=device.user_agent)
        yield page
        self.call("Target.disposeBrowserContext", {"browserContextId": context})


def above_nine(end: int) -> int:
    """The same end of a pipe, under a descriptor of 10 or more."""
    copy = fcntl.fcntl(end, fcntl.F_DUPFD_CLOEXEC, 10)
    os.close(end)
    return copy


def open_inbound_modal(page: Page) -> None:
    # The app opens on its overview (#103). The button is on a neuron's page.
    page.click("#overviewExploreBtn")
    page.click(".impactBreakdownBtn")
    page.wait_for("!!document.querySelector('#pathModal.isOpen')", "the open modal", 10)
    time.sleep(0.15)


def focus_a_neuron(page: Page) -> None:
    page.click_at(640, 360)
    time.sleep(0.25)


def tilt_the_camera(page: Page) -> None:
    page.drag((640, 360), (740, 300))
    time.sleep(0.2)


@dataclass(frozen=True)
class Device:
    width: int
    height: int
    scale: int = 1
    mobile: bool = False
    user_agent: Optional[str] = None


@dataclass(frozen=True)
class Visit:
    """One load of a page, and the pictures taken of it in turn."""

    path: str
    device: Device
    settle: float
    # The file name, and what is done on the page before the picture.
    shots: tuple[tuple[str, Optional[Callable[[Page], None]]], ...]


SAFARI = (
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
IPHONE = f"Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) {SAFARI}"
IPAD = f"Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) {SAFARI}"

VISITS = (
    Visit(
        APP,
        Device(1280, 720),
        0.25,
        (
            ("desktop-screenshot.png", None),
            ("desktop-inbound-modal.png", open_inbound_modal),
        ),
    ),
    Visit(
        APP,
        Device(720, 1280, user_agent=IPHONE),
        0.25,
        (("mobile-screenshot.png", None),),
    ),
    Visit(
        APP,
        Device(390, 844, scale=3, mobile=True, user_agent=IPHONE),
        0.25,
        (
            ("iphone-screenshot.png", None),
            ("iphone-inbound-modal.png", open_inbound_modal),
        ),
    ),
    Visit(
        APP,
        Device(820, 1180, scale=2, mobile=True, user_agent=IPAD),
        0.25,
        (
            ("ipad-screenshot.png", None),
            ("ipad-inbound-modal.png", open_inbound_modal),
        ),
    ),
    Visit(
        GRAPH,
        Device(1280, 720),
        0.4,
        (
            ("graph-desktop.png", None),
            ("graph-desktop-focus.png", focus_a_neuron),
            ("graph-desktop-tilt.png", tilt_the_camera),
        ),
    ),
)


class QuietHandler(Handler):
    def log_message(self, *args) -> None:
        """Say nothing about requests, so a warning is easy to find."""


@contextlib.contextmanager
def serve(root: Path) -> Iterator[str]:
    handler = functools.partial(QuietHandler, root.resolve())
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()


def capture(
    chromium: Chromium, origin: str, visits: tuple[Visit, ...], shots: Path
) -> None:
    """Takes the pictures of `visits` and saves them in `shots`."""
    shots.mkdir(parents=True, exist_ok=True)
    for visit in visits:
        with chromium.page(visit.device) as page:
            page.go_to(origin + visit.path)
            page.wait_for(READY, f"{visit.path}: the ready status", 180)
            time.sleep(visit.settle)
            if page.evaluate(OVERFLOWS):
                name = visit.shots[0][0]
                print(f"warning: {name} is wider than its screen", file=sys.stderr)
            for name, step in visit.shots:
                if step:
                    step(page)
                page.screenshot(shots / name)
                print(shots / name, flush=True)


def main() -> int:
    try:
        with serve(DOCS) as origin, Chromium(install_chromium(None)) as chromium:
            capture(chromium, origin, VISITS, DOCS / "screenshots")
    except Failure as failure:
        print(f"capture_screenshots: {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
