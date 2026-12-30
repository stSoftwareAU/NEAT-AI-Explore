"""Tests for the check that the published JavaScript links (`quality/link.sh`, #732)."""

import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "quality" / "link.sh"

# A page's `boot.js` loads the view with the build's id and tells the visitor when
# that fails, as the real ones do.
BOOT = """const v = 1;
try {
  await import(`./view.js?v=${v}`);
} catch (error) {
  console.error(error);
}
"""
VIEW = 'import { draw } from "../shared/draw.js";\ndraw();\n'
DRAW = "export function draw() {}\n"


class Link(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.write("docs/view/boot.js", BOOT)
        self.write("docs/view/view.js", VIEW)
        self.write("docs/shared/draw.js", DRAW)

    def write(self, name, text):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def link(self):
        return subprocess.run(
            ["bash", str(SCRIPT), str(self.directory)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_fails(self, *reasons):
        done = self.link()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        for reason in reasons:
            self.assertIn(reason, done.stderr)

    def files(self):
        return {
            path: path.read_bytes()
            for path in self.directory.rglob("*")
            if path.is_file()
        }

    def test_passes_when_everything_links_and_writes_nothing(self):
        before = self.files()
        done = self.link()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.files(), before)

    def test_fails_on_a_missing_export(self):
        self.write("docs/shared/draw.js", "export function paint() {}\n")
        self.assert_fails("docs/view/view.js", 'No matching export in "docs/shared')

    def test_fails_on_a_missing_export_of_a_namespace(self):
        self.write(
            "docs/view/view.js",
            'import * as shared from "../shared/draw.js";\nshared.paint();\n',
        )
        self.assert_fails("docs/view/view.js", '"paint"')

    def test_fails_on_an_unresolved_import(self):
        self.write("docs/view/view.js", 'import "../shared/gone.js";\n')
        self.assert_fails("docs/view/view.js", "../shared/gone.js")

    def test_fails_when_a_page_loads_a_view_that_is_not_there(self):
        self.write("docs/view/boot.js", BOOT.replace("view.js", "gone.js"))
        self.assert_fails("docs/view/boot.js", "./gone.js")

    def test_fails_on_an_import_from_another_site(self):
        self.write("docs/view/view.js", 'import "https://example.com/draw.js";\n')
        self.assert_fails("https://example.com/draw.js", "another site")

    def test_fails_on_a_syntax_error_in_a_file_that_nothing_imports(self):
        self.write("docs/worker.js", "const = 1;\n")
        self.assert_fails("docs/worker.js")

    def test_fails_when_there_is_nothing_to_check(self):
        for path in self.files():
            path.unlink()
        self.assert_fails("no JavaScript")


if __name__ == "__main__":
    unittest.main()
