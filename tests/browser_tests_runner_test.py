"""Tests for the browser test runner (`scripts/browser_tests.py`, #717).

Each test writes a small suite and runs it in the real Chromium, so a runner
that lets a broken test pass fails here.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "scripts" / "browser_tests.py"
HARNESS = REPO_ROOT / "tests" / "browser" / "harness.js"

PASSING = """
import { test } from "./harness.js";
test("adds", () => { if (1 + 1 !== 2) throw new Error("no"); });
test("waits", async () => { await new Promise((done) => setTimeout(done)); });
"""


class BrowserTestsRunner(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.suite = self.root / "tests" / "browser"
        self.suite.mkdir(parents=True)
        shutil.copy(HARNESS, self.suite)

    def run_suite(self, files, *args, **env):
        """The runner's exit code and output for a suite with `files`."""
        for name, text in files.items():
            path = self.suite / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, str(RUNNER), "--root", str(self.root), *args],
            env={**os.environ, **env},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout

    def run_case(self, body):
        """The same for a suite with one case."""
        source = f"""
import {{ test }} from "./harness.js";
test("the case", async () => {{ {body} }});
"""
        return self.run_suite({"one_test.js": source})

    def test_passes_when_every_case_passes(self):
        nested = PASSING.replace("./harness.js", "../harness.js")
        code, output = self.run_suite(
            {"a_test.js": PASSING, "more/b_test.js": nested, "helper.js": "throw 1;"}
        )
        self.assertEqual(code, 0, output)
        self.assertIn("ok tests/browser/a_test.js (2 cases)", output)
        self.assertIn("ok tests/browser/more/b_test.js (2 cases)", output)
        self.assertIn("2 files, 0 failures", output)

    def test_fails_and_names_a_failing_case(self):
        code, output = self.run_case('throw new Error("three is not four");')
        self.assertEqual(code, 1, output)
        self.assertIn("FAILED tests/browser/one_test.js (1 cases)", output)
        self.assertIn("the case\n    Error: three is not four", output)

    def test_fails_when_a_promise_in_a_case_rejects(self):
        code, output = self.run_case('await Promise.reject("not today");')
        self.assertEqual(code, 1, output)
        self.assertIn("not today", output)

    def test_fails_for_a_rejection_nobody_waits_for(self):
        source = """
import { test } from "./harness.js";
test("the culprit", () => { Promise.reject(new Error("lost")); });
test("another case", () => {});
"""
        code, output = self.run_suite({"one_test.js": source})
        self.assertEqual(code, 1, output)
        self.assertIn("the culprit\n    Uncaught Error: lost", output)
        self.assertNotIn("another case", output)

    def test_fails_when_a_module_does_not_load(self):
        absent = 'import "./absent.js";' + PASSING
        code, output = self.run_suite(
            {"absent_test.js": absent, "parse_test.js": "const = 1;"}
        )
        self.assertEqual(code, 1, output)
        self.assertEqual(output.count("the file did not load"), 2, output)
        self.assertIn("SyntaxError", output)

    def test_fails_for_a_page_that_never_reports_and_runs_the_rest(self):
        # A loop keeps the page from doing anything else, reporting included.
        hang = 'import "./harness.js"; for (;;);'
        code, output = self.run_suite(
            {"a_test.js": PASSING, "b_test.js": hang, "c_test.js": PASSING},
            "--timeout",
            "8",
        )
        self.assertEqual(code, 1, output)
        self.assertIn("FAILED tests/browser/b_test.js", output)
        self.assertIn("no report within 8 seconds", output)
        self.assertIn("ok tests/browser/a_test.js", output)
        self.assertIn("ok tests/browser/c_test.js", output)

    def test_fails_when_there_are_no_test_files(self):
        code, output = self.run_suite({"helper.js": PASSING})
        self.assertEqual(code, 1, output)
        self.assertIn("no cases found", output)

    def test_fails_for_a_file_without_cases(self):
        code, output = self.run_suite({"a_test.js": PASSING, "b_test.js": "1;"})
        self.assertEqual(code, 1, output)
        self.assertIn("FAILED tests/browser/b_test.js (0 cases)", output)
        self.assertIn("no cases found", output)

    def test_every_file_starts_with_a_clean_page(self):
        dirty = """
import { test } from "./harness.js";
test("replaces what the harness needs", () => {
  globalThis.fetch = globalThis.setTimeout = () => { throw new Error("mine"); };
  globalThis.left = "behind";
});
"""
        clean = """
import { test } from "./harness.js";
test("sees none of it", () => { if ("left" in globalThis) throw left; });
"""
        code, output = self.run_suite({"a_test.js": dirty, "b_test.js": clean})
        self.assertEqual(code, 0, output)

    def test_runs_only_the_named_files(self):
        (self.suite / "b_test.js").write_text(PASSING, encoding="utf-8")
        chosen = str(self.suite / "b_test.js")
        code, output = self.run_suite({"a_test.js": "throw 1;"}, chosen)
        self.assertEqual(code, 0, output)
        self.assertIn("1 files, 0 failures", output)

    def test_fails_for_a_named_file_that_is_not_there(self):
        code, output = self.run_suite({"a_test.js": PASSING}, "absent_test.js")
        self.assertEqual(code, 1, output)
        self.assertIn("no such test file", output)

    def test_fails_when_the_chromium_checksum_does_not_match(self):
        archive = self.root / "chromium.zip"
        archive.write_bytes(b"not the reviewed download")
        pins = json.loads((REPO_ROOT / "quality" / "tools.json").read_text("utf-8"))
        uname = os.uname()
        pins["chromium"].update(
            url=archive.as_uri(), platform=f"{uname.sysname}-{uname.machine}"
        )
        path = self.root / "tools.json"
        path.write_text(json.dumps(pins), encoding="utf-8")
        code, output = self.run_suite(
            {"a_test.js": PASSING},
            "--pins",
            str(path),
            XDG_CACHE_HOME=str(self.root / "cache"),
            BROWSER_TESTS_CHROMIUM="",
        )
        self.assertEqual(code, 1, output)
        self.assertIn("checksum mismatch", output)
        self.assertNotIn("ok ", output)

    def test_uses_the_chromium_from_the_environment(self):
        other = self.root / "chromium"
        other.write_text("#!/bin/sh\necho mine >&2\nexit 3\n", encoding="utf-8")
        other.chmod(0o755)
        code, output = self.run_suite(
            {"a_test.js": PASSING}, BROWSER_TESTS_CHROMIUM=str(other)
        )
        self.assertEqual(code, 1, output)
        self.assertIn("Chromium stopped with exit code 3\n    mine", output)

    def test_fails_when_the_chromium_from_the_environment_is_absent(self):
        code, output = self.run_suite(
            {"a_test.js": PASSING}, BROWSER_TESTS_CHROMIUM=str(self.root / "absent")
        )
        self.assertEqual(code, 1, output)
        self.assertIn("BROWSER_TESTS_CHROMIUM is not a program", output)


if __name__ == "__main__":
    unittest.main()
