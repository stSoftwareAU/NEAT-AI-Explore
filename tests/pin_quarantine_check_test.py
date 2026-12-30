"""Tests for the age gate of the pinned files (`scripts/pin_quarantine_check.py`)."""

import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from workflow_helpers import job_steps, load_workflow, run_script, triggers

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from pin_quarantine_check import problem  # noqa: E402

WORKFLOW = "dependency-quarantine.yml"
JOB = "dependency-quarantine"
STEP = "Pinned tool and library quarantine gate"


def day(days_ago):
    """The date of a day in UTC."""
    now = datetime.now(timezone.utc)
    return (now - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def hours_since_the_end_of(days_ago):
    end = datetime.strptime(day(days_ago), "%Y-%m-%d") + timedelta(days=1)
    age = datetime.now(timezone.utc) - end.replace(tzinfo=timezone.utc)
    return age.total_seconds() / 3600


def pin(**changes):
    fields = {"version": "1.2.3", "sha256": "ab" * 32, "released": day(30)}
    fields.update(changes)
    return {name: value for name, value in fields.items() if value is not None}


def library(**changes):
    entry = pin(file="lib.js", releaseDate=day(30), released=None)
    entry.update(changes)
    return {name: value for name, value in entry.items() if value is not None}


class PinQuarantineCheck(unittest.TestCase):
    """Each test runs the workflow's own step on two small pin files."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "scripts").mkdir()
        for name in ("pin_quarantine_check.py", "vendored_libraries.py"):
            shutil.copy(REPO_ROOT / "scripts" / name, self.root / "scripts")
        self.step = next(s for s in job_steps(WORKFLOW, JOB) if s.get("name") == STEP)

    def check(self, tool=None, lib=None, window="24"):
        """The exit code and output of the step for one tool and one library."""
        files = {
            "quality/tools.json": {"tool": pin() if tool is None else tool},
            "docs/vendor/manifest.json": {
                "libraries": [library() if lib is None else lib]
            },
        }
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(content), encoding="utf-8")
        return run_script(
            self.step["run"], self.root, VIBE_BUMP_QUARANTINE_HOURS=window
        )

    def test_old_pins_pass(self):
        self.assertEqual(
            self.check(), (0, "pin_quarantine_check: 2 pins are old enough\n")
        )

    def test_a_tool_or_a_library_that_is_too_young_fails(self):
        for name, pins in (
            ("tool", {"tool": pin(released=day(1))}),
            ("lib.js", {"lib": library(releaseDate=day(1))}),
        ):
            with self.subTest(pin=name):
                code, says = self.check(**pins)
                self.assertEqual(code, 1, says)
                self.assertIn(f"{name}: 1.2.3 was released on {day(1)}", says)
                self.assertIn("too recent", says)

    def test_the_release_day_does_not_count_towards_the_window(self):
        # A release late on that day is a day younger than its date says.
        old = hours_since_the_end_of(3)
        self.assertEqual(self.check(pin(released=day(3)), window=old + 0.1)[0], 1)
        self.assertEqual(self.check(pin(released=day(3)), window=old - 0.1)[0], 0)

    def test_a_date_in_the_future_fails(self):
        self.assertEqual(self.check(pin(released=day(-2)))[0], 1)

    def test_a_window_of_zero_lets_a_release_of_today_through(self):
        code, says = self.check(pin(released=day(0)), window="0")
        self.assertEqual(code, 0, says)

    def test_the_window_is_a_day_when_it_is_not_set(self):
        self.assertEqual(self.check(pin(released=day(1)), window="")[0], 1)
        self.assertEqual(self.check(pin(released=day(3)), window="")[0], 0)

    def test_a_missing_or_empty_field_fails_even_at_zero(self):
        for field in ("version", "sha256", "released"):
            for value in (None, " ", 7):
                with self.subTest(field=field, value=value):
                    code, says = self.check(pin(**{field: value}), window="0")
                    self.assertEqual(code, 1, says)
                    self.assertIn(f'tool: no "{field}"', says)
        code, says = self.check(lib=library(releaseDate=None))
        self.assertEqual(code, 1, says)
        self.assertIn('lib.js: no "releaseDate"', says)

    def test_a_malformed_date_fails(self):
        for text in ("2026-1-2", "20260102", "2026-02-30", "yesterday"):
            with self.subTest(date=text):
                code, says = self.check(pin(released=text), window="0")
                self.assertEqual(code, 1, says)
                self.assertIn(f"must be YYYY-MM-DD, not {text}", says)

    def test_an_unreadable_window_fails(self):
        for window in ("soon", "-1", "nan", "inf", "1e300"):
            with self.subTest(window=window):
                code, says = self.check(window=window)
                self.assertEqual(code, 2, says)
                self.assertIn("VIBE_BUMP_QUARANTINE_HOURS must be a number", says)

    def test_a_pin_or_a_file_of_another_shape_fails(self):
        self.assertEqual(self.check(tool="1.2.3")[0], 1)
        self.assertEqual(self.check(lib="lib.js")[0], 1)
        self.check()
        for name in ("quality/tools.json", "docs/vendor/manifest.json"):
            for text in ("{}", "[]", "not JSON", None):
                with self.subTest(file=name, text=text):
                    path = self.root / name
                    kept = path.read_text("utf-8")
                    path.unlink() if text is None else path.write_text(text)
                    code, says = run_script(self.step["run"], self.root)
                    path.write_text(kept)
                    self.assertEqual(code, 1, says)
                    self.assertIn("pin_quarantine_check: ", says)


class Boundary(unittest.TestCase):
    """The moment that a pin comes of age."""

    def test_just_inside_at_and_just_outside_the_window(self):
        one = ("tool", pin(released="2026-03-01"), "released")
        window = timedelta(hours=24)
        of_age = datetime(2026, 3, 3, tzinfo=timezone.utc)
        second = timedelta(seconds=1)
        self.assertIn(
            "from 2026-03-03 00:00 UTC", problem(one, window, of_age - second)
        )
        self.assertIsNone(problem(one, window, of_age))
        self.assertIsNone(problem(one, window, of_age + second))


class Workflow(unittest.TestCase):
    def test_the_required_job_runs_the_gate_on_every_pull_request(self):
        workflow = load_workflow(WORKFLOW)
        pull_request = triggers(workflow)["pull_request"]
        self.assertNotIn("paths", pull_request)
        self.assertNotIn("paths-ignore", pull_request)
        # The rulesets require the check by this name.
        self.assertNotIn("name", workflow["jobs"][JOB])
        step = next(s for s in job_steps(WORKFLOW, JOB) if s.get("name") == STEP)
        self.assertNotIn("if", step)
        self.assertNotIn("continue-on-error", step)
        self.assertIn("scripts/pin_quarantine_check.py", step["run"])
        self.assertEqual(
            step["env"]["VIBE_BUMP_QUARANTINE_HOURS"],
            "${{ vars.VIBE_BUMP_QUARANTINE_HOURS || '24' }}",
        )


if __name__ == "__main__":
    unittest.main()
