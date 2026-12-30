"""Tests for the JavaScript lint (`quality/lint.sh` and `biome.json`, #731)."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "quality" / "lint.sh"

# The only JavaScript that may go without linting. Files leave this list; none
# joins it.
NOT_LINTED = (
    "docs/app.js",
    "docs/graph/graph.js",
    "docs/starfield/starfield.js",
    "docs/sankey/sankey.js",
    "docs/sw.js",
    "docs/shared/theme.js",
    "docs/vendor/",
    "docs/evidence/",
)


class Lint(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        settings = (ROOT / "biome.json").read_bytes()
        (self.directory / "biome.json").write_bytes(settings)

    def write(self, name, text):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def lint(self, *options):
        return subprocess.run(
            ["bash", str(SCRIPT), str(self.directory), *options],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_passes_when_there_is_no_finding(self):
        self.write("docs/shared/code.js", "export const a = 1;\n")
        done = self.lint()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_fails_on_an_error_in_a_shared_module(self):
        self.write("docs/shared/code.js", "debugger;\n")
        done = self.lint()
        self.assertEqual(done.returncode, 1)
        self.assertIn("docs/shared/code.js", done.stdout + done.stderr)

    def test_fails_on_a_warning(self):
        self.write("docs/shared/code.js", "const unused = 1;\n")
        self.assertEqual(self.lint().returncode, 1)

    def test_keeps_the_rules_deno_lint_had(self):
        # Biome has these too, but does not switch them on by itself.
        cases = {
            "noVar": "export var a = 1;\n",
            "useAwait": "export async function f() {\n  return 1;\n}\n",
            "noEmptyBlockStatements": "export function f() {}\n",
        }
        for rule, text in cases.items():
            with self.subTest(rule):
                self.write("docs/shared/code.js", text)
                done = self.lint()
                self.assertEqual(done.returncode, 1)
                self.assertIn(rule, done.stdout + done.stderr)

    def test_lints_every_file_that_is_not_on_the_list(self):
        # A copy of the tree in which every JavaScript file breaks a rule.
        listing = subprocess.check_output(
            ["git", "ls-files", "*.js", "*.mjs", "*.cjs"], cwd=ROOT, text=True
        )
        files = set(listing.splitlines())
        for name in files:
            self.write(name, "debugger;\n")
        report = json.loads(self.lint("--reporter=json").stdout)
        linted = {found["location"]["path"] for found in report["diagnostics"]}
        self.assertIn("docs/shared/config.js", linted)
        missed = {name for name in files - linted if not name.startswith(NOT_LINTED)}
        self.assertEqual(missed, set())


if __name__ == "__main__":
    unittest.main()
