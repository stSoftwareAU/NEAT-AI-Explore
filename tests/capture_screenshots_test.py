"""Tests for the screenshot script (`scripts/capture_screenshots.py`, #734).

A small page of its own stands in for the app, in the real Chromium.
"""

import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import capture_screenshots as script  # noqa: E402
from capture_screenshots import APP, GRAPH, Device, Failure, Visit  # noqa: E402

# Ready after 100 ms, 1500 pixels tall, and it keeps a list of what the mouse
# did. As in the app, the button of the modal is there once the overview is left.
# It is below the first screen.
PAGE = """<!doctype html>
<meta name="viewport" content="width=device-width">
<style>p, body { margin: 0 } body { height: 1500px } button { margin-top: 1300px }</style>
<p id="status"></p>
<a id="overviewExploreBtn">Explore</a>
<button class="impactBreakdownBtn" hidden>Inspect</button>
<div id="pathModal"></div>
<script>
const seen = [];
for (const type of ["mousedown", "mousemove", "mouseup"]) {
  addEventListener(type, (e) => seen.push([type, e.clientX, e.clientY, e.buttons]));
}
const inspect = document.querySelector("button");
overviewExploreBtn.onclick = () => inspect.hidden = false;
inspect.onclick = () => pathModal.className = "isOpen";
setTimeout(() => document.getElementById("status").className = "ok", 100);
</script>
"""


def visit(device, shots=(("page.png", None),)):
    return Visit("", device, 0, tuple(shots))


class CaptureScreenshots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        program = script.install_chromium(None)
        cls.chromium = script.Chromium(program)
        cls.addClassCleanup(cls.chromium.__exit__)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.index = self.root / "index.html"
        self.index.write_text(PAGE, encoding="utf-8")
        self.shots = self.root / "shots" / "new"

    def capture(self, *visits):
        with script.serve(self.root) as origin, mock.patch("builtins.print") as says:
            script.capture(self.chromium, origin, visits, self.shots)
        return [str(call.args[0]) for call in says.call_args_list]

    def size(self, name="page.png"):
        """The width and height that a PNG says it has."""
        data = (self.shots / name).read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        return struct.unpack(">II", data[16:24])

    def test_a_desktop_picture_holds_the_whole_page(self):
        self.capture(visit(Device(1280, 720)))
        self.assertEqual(self.size(), (1280, 1500))

    def test_a_mobile_picture_is_scaled(self):
        self.capture(visit(Device(390, 844, scale=3, mobile=True)))
        self.assertEqual(self.size(), (390 * 3, 1500 * 3))

    def test_the_page_sees_the_device(self):
        found = []
        device = Device(390, 844, scale=3, mobile=True, user_agent="A phone")

        def look(page):
            found.append(
                page.evaluate(
                    "[innerWidth, innerHeight, devicePixelRatio,"
                    " navigator.userAgent, 'ontouchstart' in window]"
                )
            )

        self.capture(visit(device, [("page.png", look)]))
        self.assertEqual(found, [[390, 844, 3, "A phone", True]])

    def test_the_modal_is_opened_by_its_button(self):
        found = []

        def look(page):
            script.open_inbound_modal(page)
            found.append(page.evaluate("pathModal.className"))

        self.capture(visit(Device(390, 844, mobile=True), [("page.png", look)]))
        self.assertEqual(found, ["isOpen"])

    def test_the_graph_is_clicked_and_then_dragged(self):
        found = []

        def look(page):
            script.focus_a_neuron(page)
            script.tilt_the_camera(page)
            # Chromium can report one move of its own before the first click.
            found.extend(e for e in page.evaluate("seen") if e[1:3] != [0, 0])

        self.capture(visit(Device(1280, 720), [("page.png", look)]))
        self.assertEqual(
            found,
            [
                ["mousemove", 640, 360, 0],
                ["mousedown", 640, 360, 1],
                ["mouseup", 640, 360, 0],
                ["mousemove", 640, 360, 0],
                ["mousedown", 640, 360, 1],
                ["mousemove", 740, 300, 1],
                ["mouseup", 740, 300, 0],
            ],
        )

    def test_warns_about_a_page_wider_than_its_screen(self):
        wide = PAGE.replace("height: 1500px", "width: 1400px")
        self.index.write_text(wide, encoding="utf-8")
        says = self.capture(visit(Device(1280, 720)))
        self.assertIn("warning: page.png is wider than its screen", says)

    def test_each_visit_starts_with_empty_storage(self):
        found = []

        def look(page):
            found.append(page.evaluate("localStorage.length"))
            page.evaluate("localStorage.setItem('a', 'b')")

        one = visit(Device(1280, 720), [("page.png", look)])
        self.capture(one, one)
        self.assertEqual(found, [0, 0])

    def test_fails_when_the_page_is_never_ready(self):
        self.index.write_text(PAGE.replace('"ok"', '"error"'), encoding="utf-8")
        with script.serve(self.root) as origin:
            with self.chromium.page(Device(1280, 720)) as page:
                page.go_to(origin)
                with self.assertRaisesRegex(Failure, "the status: not there"):
                    page.wait_for(script.READY, "the status", 0.3)

    def test_fails_when_the_page_does_not_load(self):
        with self.chromium.page(Device(1280, 720)) as page:
            with self.assertRaisesRegex(Failure, "did not load"):
                page.go_to("http://127.0.0.1:1/")

    def test_fails_with_the_reason_when_chromium_stops(self):
        program = self.root / "chromium"
        program.write_text("#!/bin/sh\necho no display >&2\nexit 1\n")
        program.chmod(0o755)
        with script.Chromium(str(program)) as chromium:
            with self.assertRaisesRegex(Failure, "no display"):
                with chromium.page(Device(1280, 720)):
                    self.fail("there is no page")


class CaptureList(unittest.TestCase):
    """The files and settings that the TypeScript script had."""

    def test_the_ten_pictures_and_their_devices(self):
        safari = "Version/17.0 Mobile/15E148 Safari/604.1"
        found = {
            name: (
                v.path,
                v.device.width,
                v.device.height,
                v.device.scale,
                v.device.mobile,
            )
            for v in script.VISITS
            for name, _ in v.shots
        }
        desktop, iphone, ipad, graph = (
            (APP, 1280, 720, 1, False),
            (APP, 390, 844, 3, True),
            (APP, 820, 1180, 2, True),
            (GRAPH, 1280, 720, 1, False),
        )
        self.assertEqual(
            found,
            {
                "desktop-screenshot.png": desktop,
                "desktop-inbound-modal.png": desktop,
                "mobile-screenshot.png": (APP, 720, 1280, 1, False),
                "iphone-screenshot.png": iphone,
                "iphone-inbound-modal.png": iphone,
                "ipad-screenshot.png": ipad,
                "ipad-inbound-modal.png": ipad,
                "graph-desktop.png": graph,
                "graph-desktop-focus.png": graph,
                "graph-desktop-tilt.png": graph,
            },
        )
        agents = [v.device.user_agent for v in script.VISITS]
        self.assertEqual([agents[0], agents[4]], [None, None])
        for agent, device in zip(agents[1:4], ("iPhone", "iPhone", "iPad")):
            self.assertIn(f"({device}; CPU ", agent)
            self.assertTrue(agent.endswith(safari), agent)

    def test_the_committed_pictures_are_the_ones_on_the_list(self):
        listed = {name for v in script.VISITS for name, _ in v.shots}
        kept = {p.name for p in (script.DOCS / "screenshots").glob("*.png")}
        self.assertEqual(kept, listed)

    def test_the_app_is_given_the_example_snapshot(self):
        self.assertEqual(
            parse_qs(urlsplit(APP).query), {"snapshotUrl": [script.SNAPSHOT_URL]}
        )


if __name__ == "__main__":
    unittest.main()
