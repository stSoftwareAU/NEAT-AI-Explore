"""Tests that the Python scripts need nothing beyond the standard library.

They run on machines where nothing is installed for them (#228, #702).
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


RUN = """
import runpy, sys
try:
    runpy.run_path(sys.argv[1])
except ModuleNotFoundError as error:
    print(error.name)
"""


def missing_module(script):
    """What `script` cannot import without installed packages, or `None`.

    -S keeps installed packages off the path. `run_path` does not name the
    script `__main__`, so its command line does not run.
    """
    done = subprocess.run(
        [sys.executable, "-I", "-S", "-c", RUN, str(script)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return done.stdout.strip() or None


class PythonDependencies(unittest.TestCase):
    def test_the_scripts_import_only_the_standard_library(self):
        scripts = [
            path
            for folder in ("helpers", "scripts")
            for path in sorted((REPO_ROOT / folder).glob("*.py"))
        ]
        names = [script.name for script in scripts]
        self.assertIn("server.py", names)
        self.assertIn("inject_build_id.py", names)
        for script in scripts:
            with self.subTest(script=script.name):
                self.assertIsNone(missing_module(script))

    def test_a_third_party_import_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp, "script.py")
            script.write_text("import json\nimport yaml\n", encoding="utf-8")
            self.assertEqual(missing_module(script), "yaml")

    def test_no_file_lists_packages_to_install(self):
        found = [
            path.name
            for pattern in ("requirements*.txt", "pyproject.toml")
            for path in REPO_ROOT.glob(pattern)
        ]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
