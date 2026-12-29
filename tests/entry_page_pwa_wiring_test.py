"""Tests that every entry page is wired into the PWA and its build ID (#549).

An entry page is a folder in `docs/` with an `index.html`. PR #548 added two of
them without the wiring, so the wrong page was served offline and the literal
`__BUILD_ID__` was published. The pages and the files that need a build ID are
found here, not listed, so a new page without the wiring fails.

`tests/browser/entry_page_pwa_wiring_test.js` has the case that runs `docs/sw.js`.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from workflow_helpers import load_workflow, run_script

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SCRIPT = ROOT / "scripts" / "inject_build_id.py"
PLACEHOLDER = "__BUILD_ID__"

# The files that need a build ID, by name, so that finding none of them fails.
APP_SHELL = [
    "docs/index.html",
    "docs/boot.js",
    "docs/graph/index.html",
    "docs/graph/boot.js",
    "docs/starfield/index.html",
    "docs/starfield/boot.js",
    "docs/dag/index.html",
    "docs/dag/boot.js",
    "docs/subgraph/index.html",
    "docs/subgraph/boot.js",
    "docs/compare/index.html",
    "docs/compare/boot.js",
    "docs/sankey/index.html",
    "docs/sankey/boot.js",
    "docs/sw.js",
]


def entry_pages():
    """The names of the folders in `docs/` that hold an entry page."""
    return sorted(file.parent.name for file in DOCS.glob("*/index.html"))


def page_assets():
    """The scripts and styles beside the entry pages, relative to `docs/`."""
    return [
        file.relative_to(DOCS).as_posix()
        for page in entry_pages()
        for file in sorted((DOCS / page).iterdir())
        if file.is_file() and file.suffix in (".js", ".css")
    ]


def static_files():
    """What `docs/sw.js` keeps for offline use, without `?v=` and the `./`."""
    source = (DOCS / "sw.js").read_text(encoding="utf-8")
    block = re.search(r"const STATIC_FILES = \[(.*?)\];", source, re.DOTALL)
    return set(re.findall(r"""["'`]\./([^"'`?]+)""", block[1]))


def placeholder_files():
    """The published files that hold the placeholder, relative to the root.

    `archive/` quotes it in prose, and `vendor/` is never rewritten.
    """
    return sorted(
        file.relative_to(ROOT).as_posix()
        for file in DOCS.rglob("*")
        if file.suffix in (".html", ".js", ".css")
        and file.relative_to(DOCS).parts[0] not in ("archive", "vendor")
        and PLACEHOLDER in file.read_text(encoding="utf-8")
    )


class EntryPageWiring(unittest.TestCase):
    def test_the_browser_tests_know_every_entry_page(self):
        listed = json.loads((ROOT / "tests/browser/entry_pages.json").read_text())
        self.assertEqual(listed, entry_pages())

    def test_every_entry_page_and_its_assets_are_kept_for_offline_use(self):
        shells = ["index.html", *(f"{page}/index.html" for page in entry_pages())]
        missing = set(shells + page_assets()) - static_files()
        self.assertEqual(missing, set(), "add these to STATIC_FILES in docs/sw.js")

    def test_the_shared_modules_of_every_entry_page_are_kept_for_offline_use(self):
        imported = {
            f"shared/{name}"
            for asset in page_assets()
            for name in re.findall(
                r"""\bfrom\s+["']\.\./shared/([^"']+)["']""",
                (DOCS / asset).read_text(encoding="utf-8"),
            )
        }
        self.assertTrue(imported)
        missing = imported - static_files()
        self.assertEqual(missing, set(), "add these to STATIC_FILES in docs/sw.js")


class BuildId(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="build-id-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, files, content):
        for name in files:
            file = self.root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(content.encode())

    def inject(self, build_id):
        done = subprocess.run(
            [sys.executable, SCRIPT, build_id],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def assert_contents(self, files, content):
        for name in files:
            with self.subTest(file=name):
                self.assertEqual((self.root / name).read_bytes(), content.encode())

    def test_the_files_that_need_a_build_id_are_the_app_shell(self):
        self.assertEqual(placeholder_files(), sorted(APP_SHELL))

    def test_reaches_every_file_and_changes_only_the_placeholder(self):
        text = "<p>é ✓</p>\r\nid: {0}\r\n{0}\nno newline at end"
        files = placeholder_files()
        self.write(files, text.format(PLACEHOLDER))
        self.inject("abc1234")
        self.assert_contents(files, text.format("abc1234"))

    def test_a_failed_injection_stops_the_deploy_before_it_publishes(self):
        steps = load_workflow("deploy.yml")["jobs"]["build"]["steps"]
        inject = next(
            index
            for index, step in enumerate(steps)
            if "inject_build_id" in step.get("run", "")
        )
        upload = next(
            index
            for index, step in enumerate(steps)
            if step.get("uses", "").startswith("actions/upload-pages-artifact@")
        )
        self.assertLess(inject, upload)
        self.assertNotIn("continue-on-error", steps[inject])
        self.assertNotIn("if", steps[inject])

        sha = "0123456789abcdef0123456789abcdef01234567"
        script = steps[inject]["run"]
        files = placeholder_files()
        (self.root / "scripts").mkdir()
        shutil.copy(SCRIPT, self.root / "scripts")

        self.write(files, f"{PLACEHOLDER}\n")
        code, output = run_script(script, self.root, GITHUB_SHA=sha)
        self.assertEqual(code, 0, output)
        self.assert_contents(files, f"{sha[:8]}\n")

        self.write(files, f"{PLACEHOLDER}\n")
        self.write(["docs/sw.js"], "no placeholder\n")
        code, output = run_script(script, self.root, GITHUB_SHA=sha)
        self.assertNotEqual(code, 0)
        self.assertIn("./docs/sw.js", output)


if __name__ == "__main__":
    unittest.main()
