"""Tests for the scripts in `a11y.yml`, each run as the job runs it.

`a11y` is a required check, so its triggers can't filter paths: a pull request
that touches no page would wait for it for ever. The `changes` step decides
whether to scan instead (#652). The other two scripts install `pa11y-ci`, trying
again after a network error (PR #473), and serve `docs/` (#702).
"""

import socket
import tempfile
import unittest
from pathlib import Path

from workflow_helpers import (
    git,
    job_steps,
    load_workflow,
    run_script,
    step_script,
    triggers,
)

ROOT = Path(__file__).resolve().parent.parent


def script(name):
    return step_script("a11y.yml", "a11y", name)


class ScriptTest(unittest.TestCase):
    def new_folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)


class WhenToScan(ScriptTest):
    def scan(self, *files, base="HEAD~1"):
        """What the `changes` step decides for a commit that changes `files`."""
        folder = self.new_folder()
        git(folder, "init", "--quiet")
        git(folder, "commit", "--quiet", "--allow-empty", "-m", "base")
        for file in files:
            path = folder / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("changed", encoding="utf-8")
        git(folder, "add", "--all")
        git(folder, "commit", "--quiet", "--allow-empty", "-m", "change")
        output = folder / ".git" / "output"
        code, log = run_script(
            script("Detect scanned-input changes"),
            folder,
            BASE_SHA=base,
            GITHUB_OUTPUT=output,
        )
        self.assertEqual(code, 0, log)
        return output.read_text(encoding="utf-8").strip()

    def check(self, files, expected):
        for file in files:
            with self.subTest(file=file):
                self.assertEqual(self.scan("helpers/x.ts", file), expected)

    def test_scans_when_a_scanned_file_changes(self):
        self.check(
            [
                "docs/index.html",
                "docs/shared/app.js",
                "pa11yci.json",
                ".github/workflows/a11y.yml",
                "helpers/server.py",
            ],
            "scan=true",
        )

    def test_skips_when_only_other_files_change(self):
        self.check(
            [
                "helpers/server.sh",
                "scripts/verify_csp.ts",
                "tests/browser/pwa_test.js",
                "README.md",
                "notdocs/index.html",
                "pa11yci.json.bak",
            ],
            "scan=false",
        )

    def test_skips_when_nothing_changes(self):
        self.assertEqual(self.scan(), "scan=false")

    def test_scans_when_there_is_no_base_to_compare_with(self):
        # Empty, the zeros of a new branch, and a commit that isn't there.
        for base in ("", "0" * 40, "f" * 40):
            with self.subTest(base=base):
                self.assertEqual(self.scan("helpers/x.ts", base=base), "scan=true")

    def test_no_trigger_filters_paths(self):
        events = triggers(load_workflow("a11y.yml"))
        for event in ("pull_request", "push"):
            with self.subTest(event=event):
                self.assertTrue({"paths", "paths-ignore"}.isdisjoint(events[event]))

    def test_every_step_after_the_decision_waits_for_it(self):
        checkout, changes, *rest = job_steps("a11y.yml", "a11y")
        # The base commit has to be there to compare with.
        self.assertEqual(checkout["with"]["fetch-depth"], 0)
        self.assertEqual(changes["id"], "changes")
        self.assertTrue(rest)
        for step in rest:
            with self.subTest(step=step.get("name") or step["uses"]):
                self.assertEqual(step["if"], "steps.changes.outputs.scan == 'true'")


class Install(ScriptTest):
    def install(self, failures):
        """The exit code, and what npm was asked, when it fails that often."""
        folder = self.new_folder()
        calls = folder / "calls"
        calls.write_text("", encoding="utf-8")
        stubs = (
            'npm() { echo "$*" >> "$CALLS"; '
            f'[ "$(wc -l < "$CALLS")" -gt {failures} ]; }}\n'
            "sleep() { :; }\n"
        )
        code, _ = run_script(stubs + script("Install pa11y-ci"), folder, CALLS=calls)
        return code, calls.read_text(encoding="utf-8").splitlines()

    def test_tries_again_after_a_failure(self):
        for failures in (0, 1, 2):
            with self.subTest(failures=failures):
                code, calls = self.install(failures)
                self.assertEqual((code, len(calls)), (0, failures + 1))
                for call in calls:
                    self.assertRegex(call, r"^install -g pa11y-ci@\S+$")

    def test_fails_after_the_third_failure(self):
        code, calls = self.install(failures=99)
        self.assertEqual((code, len(calls)), (1, 3))


class Serve(ScriptTest):
    def serve(self, cwd, wait):
        """The exit code and output of the step, on a free port."""
        with socket.create_server(("127.0.0.1", 0)) as server:
            port = server.getsockname()[1]
        step = script("Serve docs/ in the background").replace("8080", str(port))
        # The job's end stops the server; here the trap does. Without `|| true`
        # it would fail the step when the server has already gone.
        before = (
            "trap 'kill $(jobs -p) 2>/dev/null || true' EXIT\n"
            f"sleep() {{ command sleep {wait}; }}\n"
        )
        return run_script(before + step, cwd, RUNNER_TEMP=self.new_folder())

    def test_brings_the_server_up(self):
        code, output = self.serve(ROOT, wait=0.5)
        self.assertEqual(code, 0, output)
        self.assertIn("server is up", output)

    def test_fails_and_says_why_when_the_server_does_not_start(self):
        # Python needs a moment to write its error before the log is read.
        code, output = self.serve(self.new_folder(), wait=0.1)
        self.assertEqual(code, 1, output)
        self.assertIn("can't open file", output)


if __name__ == "__main__":
    unittest.main()
