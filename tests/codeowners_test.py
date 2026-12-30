"""Tests that CODEOWNERS names who must review the privileged paths (#361).

What runs in the workflows can read the repository's secrets, push to the
default branch and publish the site. GitHub asks for a code owner's review only
where a rule names one.
"""

import unittest
from pathlib import Path

CODEOWNERS = Path(__file__).resolve().parent.parent / ".github" / "CODEOWNERS"


class Codeowners(unittest.TestCase):
    def test_the_privileged_paths_belong_to_the_developers(self):
        lines = CODEOWNERS.read_text(encoding="utf-8").splitlines()
        rules = [line.split() for line in lines if line and not line.startswith("#")]
        # The last rule for a path wins, on GitHub as in this dictionary.
        owners = {path: names for path, *names in rules}
        for path in ("/.github/workflows/", "/.github/actions/"):
            with self.subTest(path=path):
                self.assertIn("@stSoftwareAU/developers", owners[path])
        for path, names in owners.items():
            with self.subTest(path=path):
                self.assertTrue(names, "a rule with no owner takes the owner away")


if __name__ == "__main__":
    unittest.main()
