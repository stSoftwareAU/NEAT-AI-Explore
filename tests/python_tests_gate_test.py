"""Tests for the Python test gate (`quality/python_tests.sh`, #716)."""

import subprocess
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "quality" / "python_tests.sh"

CASE = """
import unittest

class Case(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(1 + 1, {answer})
"""


class PythonTestsGate(unittest.TestCase):
    def run_gate(self, files):
        """The gate's exit code and output for a directory with `files`."""
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                Path(tmp, name).write_text(text, encoding="utf-8")
            done = subprocess.run(
                ["bash", str(GATE), tmp],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
        return done.returncode, done.stdout

    def test_passes_when_every_test_passes(self):
        code, output = self.run_gate({"sum_test.py": CASE.format(answer=2)})
        self.assertEqual(code, 0, output)

    def test_fails_and_names_a_failing_test(self):
        good = CASE.format(answer=2)
        bad = CASE.format(answer=3)
        code, output = self.run_gate({"a_test.py": good, "b_test.py": bad})
        self.assertEqual(code, 1, output)
        self.assertIn("b_test.Case.test_sum", output)

    def test_fails_when_a_test_file_does_not_load(self):
        code, output = self.run_gate({"broken_test.py": "import no_such_module"})
        self.assertEqual(code, 1, output)
        self.assertIn("no_such_module", output)

    def test_fails_when_there_are_no_tests(self):
        # `helper.py` does not match the pattern, so nothing is collected.
        code, output = self.run_gate({"helper.py": CASE.format(answer=2)})
        self.assertEqual(code, 1, output)
        self.assertIn("no tests ran", output)


if __name__ == "__main__":
    unittest.main()
