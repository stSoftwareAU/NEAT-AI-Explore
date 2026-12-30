"""Tests for the formatting check (`quality/format.sh`, #730)."""

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "quality" / "format.sh"

# One badly formatted and one well formatted file of each kind.
FILES = {
    "code.js": ("const a = {b:1}\n", "const a = { b: 1 };\n"),
    "data.json": ('{"a":1}\n', '{ "a": 1 }\n'),
    "settings.jsonc": ('{"a":1} // one\n', '{ "a": 1 } // one\n'),
    "notes.md": ("# Notes\n* one\n", "# Notes\n\n- one\n"),
    "page.css": ("a{color:red}\n", "a {\n  color: red;\n}\n"),
    "page.html": ("<p   >Hi</p>\n", "<p>Hi</p>\n"),
    "steps.yml": ("a:   1\n", "a: 1\n"),
}


class Format(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        settings = (ROOT / "dprint.json").read_bytes()
        (self.directory / "dprint.json").write_bytes(settings)

    def write(self, name, text):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def format(self, *arguments):
        return subprocess.run(
            ["bash", str(SCRIPT), *arguments],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_check_passes_on_well_formatted_files(self):
        for name, (_, good) in FILES.items():
            self.write(name, good)
        done = self.format("--check", str(self.directory))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_check_fails_on_each_kind_of_file_and_leaves_it_alone(self):
        for name, (bad, _) in FILES.items():
            with self.subTest(name):
                path = self.write(name, bad)
                done = self.format("--check", str(self.directory))
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(name, done.stdout + done.stderr)
                self.assertEqual(path.read_text(encoding="utf-8"), bad)
                path.unlink()

    def test_formats_each_kind_of_file(self):
        paths = {name: self.write(name, bad) for name, (bad, _) in FILES.items()}
        done = self.format(str(self.directory))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        for name, (_, good) in FILES.items():
            with self.subTest(name):
                self.assertEqual(paths[name].read_text(encoding="utf-8"), good)

    def test_leaves_the_vendored_libraries_alone(self):
        self.write("docs/shared/code.js", FILES["code.js"][1])
        self.write("docs/vendor/library.js", FILES["code.js"][0])
        done = self.format("--check", str(self.directory))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_refuses_an_unknown_option(self):
        done = self.format("--chekc")
        self.assertEqual(done.returncode, 2)
        self.assertIn("--chekc", done.stderr)


if __name__ == "__main__":
    unittest.main()
