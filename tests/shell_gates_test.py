"""Tests for the gates over the shell scripts: bash syntax and ShellCheck.

Bash has no compile step, so without `quality/bash_syntax.sh` (#479) and
`quality/shellcheck.sh` (#480) a broken script could reach the default branch.
These run the real gates over folders with good and bad scripts.
"""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GOOD = '#!/usr/bin/env bash\nset -euo pipefail\nname="world"\necho "hello ${name}"\n'


class ShellGate:
    """What both gates must do. Each gate names its script and a bad one."""

    gate: str
    bad: str

    def run_gate(self, root):
        """The gate's exit code and output over the folder `root`."""
        done = subprocess.run(
            ["bash", str(REPO_ROOT / "quality" / self.gate), str(root)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout

    def run_over(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                Path(tmp, name).write_text(text, encoding="utf-8")
            return self.run_gate(tmp)

    def test_passes_good_scripts(self):
        code, output = self.run_over({"good.sh": GOOD, "also good.sh": GOOD})
        self.assertEqual(code, 0, output)
        self.assertIn("2 script(s)", output)

    def test_fails_and_names_a_bad_script(self):
        code, output = self.run_over({"good.sh": GOOD, "bad.sh": self.bad})
        self.assertEqual(code, 1, output)
        self.assertIn("bad.sh", output)

    def test_looks_at_shell_scripts_only(self):
        code, output = self.run_over({"notes.txt": self.bad})
        self.assertEqual(code, 0, output)
        self.assertIn("nothing to check", output)

    def test_fails_when_the_folder_is_missing(self):
        code, output = self.run_gate("/no/such/folder")
        self.assertEqual(code, 1, output)
        self.assertIn("scan root not found", output)

    def test_passes_the_scripts_of_this_repository(self):
        code, output = self.run_gate(REPO_ROOT)
        self.assertEqual(code, 0, output)


class BashSyntax(ShellGate, unittest.TestCase):
    gate = "bash_syntax.sh"
    bad = "if true; then\n  echo oops\n"


@unittest.skipUnless(shutil.which("shellcheck"), "needs shellcheck")
class ShellCheck(ShellGate, unittest.TestCase):
    gate = "shellcheck.sh"
    # SC2154, a warning: the variable is used but never set.
    bad = "#!/usr/bin/env bash\necho $undefined\n"


if __name__ == "__main__":
    unittest.main()
