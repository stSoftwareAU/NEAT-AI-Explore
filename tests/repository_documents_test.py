"""Tests for the documents of the repository and what `docs/` publishes."""

import json
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from workflow_helpers import git

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"


def read(path):
    return (REPO_ROOT / path).read_text(encoding="utf-8")


class RetiredRuntime(unittest.TestCase):
    """The repository dropped it in #704. Only its history still names it."""

    NAME = "De" + "no"  # In two parts, to keep the name out of here.
    HISTORY = ("CHANGELOG.md", "docs/archive", "docs/evidence")

    def files_that_name_it(self, root):
        outside = [f":(exclude){path}" for path in self.HISTORY]
        search = ["git", "grep", "-ilw", "--untracked", self.NAME, "--", *outside]
        found = subprocess.run(
            search, cwd=root, stdout=subprocess.PIPE, text=True, check=False
        )
        # 1 is no match. Anything else is a search that did not run.
        self.assertIn(found.returncode, (0, 1))
        return found.stdout.split()

    def test_only_the_history_names_it(self):
        self.assertEqual(self.files_that_name_it(REPO_ROOT), [])

    def test_a_new_mention_is_found(self):
        with tempfile.TemporaryDirectory() as root:
            git(root, "init", "-q")
            for name in ("README.md", "scripts/a.sh", *self.HISTORY):
                path = Path(root, name)
                path = path if path.suffix else path / "old.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"run {self.NAME.lower()} test\n", encoding="utf-8")
            Path(root, "other.md").write_text(f"{self.NAME}minator\n", encoding="utf-8")
            self.assertEqual(
                self.files_that_name_it(root), ["README.md", "scripts/a.sh"]
            )

    def test_no_typescript_is_left(self):
        found = subprocess.run(
            ["git", "ls-files", "*.ts", "*.tsx"],
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            text=True,
            check=True,
        )
        self.assertEqual(found.stdout, "")


class RootDocuments(unittest.TestCase):
    def test_the_expected_ones_exist(self):
        """GitHub shows these to contributors and reporters (#207, #356)."""
        for name in ("CONTRIBUTING.md", "CHANGELOG.md", "SECURITY.md"):
            with self.subTest(name=name):
                self.assertTrue((REPO_ROOT / name).is_file())

    def test_security_says_what_a_reporter_and_a_responder_need(self):
        text = read("SECURITY.md").lower()
        for need, words in {
            "a private way to report": ("vulnerabilit", "security@stsoftware.com.au"),
            "an emergency bump": (
                "emergency",
                "quality/tools.json",
                "docs/vendor/manifest.json",
                "quarantine",
            ),
            "how to lift the quarantine and put it back": (
                "vibe_bump_quarantine_hours",
                "re-run",
                "restore",
            ),
        }.items():
            for word in words:
                with self.subTest(need=need, word=word):
                    self.assertIn(word, text)

    def test_security_supports_the_current_release_line(self):
        """In the table of supported versions (#362)."""
        major, minor, _ = json.loads(read("version.json"))["version"].split(".")
        self.assertRegex(
            read("SECURITY.md"), rf"(?m)^\| {major}\.{minor}\.x +\| ✅ yes +\|$"
        )


class Readme(unittest.TestCase):
    def test_every_entry_page_is_in_it(self):
        """By its path, so that no page is published unannounced (#632)."""
        pages = sorted(path.parent.name for path in DOCS.glob("*/index.html"))
        self.assertIn("starfield", pages)
        # The starfield only loads the graph page's code, and is described there.
        pages.remove("starfield")
        readme = read("README.md")
        for page in pages:
            with self.subTest(page=page):
                self.assertIn(f"docs/{page}/", readme)

    def test_it_says_what_the_compare_page_opens(self):
        readme = read("README.md")
        for path in ("docs/compare/index.html", "/dag/", "/sankey/", "/subgraph/"):
            with self.subTest(path=path):
                self.assertIn(path, readme)


class Head(HTMLParser):
    """Collects the language and the `<meta>` tags of a page."""

    def __init__(self, page):
        super().__init__()
        self.lang = None
        self.metas = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if tag == "html":
            self.lang = dict(attrs).get("lang")
        elif tag == "meta":
            self.metas.append(dict(attrs))


class PublishedFiles(unittest.TestCase):
    def test_no_private_repository_is_named(self):
        """Readers of the public site cannot open one (#596)."""
        private = "Vibe" + "Coding"  # In two parts, to keep the name out of here.
        kinds = {".md", ".html", ".txt", ".json", ".js", ".css"}
        files = [path for path in DOCS.rglob("*") if path.suffix in kinds]
        self.assertTrue(files)
        found = [path for path in files if private.encode() in path.read_bytes()]
        self.assertEqual(found, [])

    def test_pr_summaries_are_in_the_archive(self):
        """The root of `docs/` is for the site itself (#208)."""
        self.assertTrue(list(DOCS.glob("archive/**/pr-summary-*.md")))
        self.assertEqual(list(DOCS.glob("pr-summary-*.md")), [])

    def test_the_evidence_page_has_a_complete_head(self):
        """The accessibility run in CI does not open this page (#419)."""
        head = Head(read("docs/evidence/loading-fix-evidence.html"))
        self.assertTrue(head.lang, "screen readers need the language")
        self.assertIn({"charset": "utf-8"}, head.metas)
        [viewport] = [m["content"] for m in head.metas if m.get("name") == "viewport"]
        self.assertIn("width=device-width", viewport)


if __name__ == "__main__":
    unittest.main()
