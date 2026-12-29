"""Tests that a workflow installs exact versions from npm (#617).

`npm install -g pa11y-ci` takes whatever the registry serves at that moment, so a
hijacked release would run as soon as it is published. A `run:` step is not a
manifest, so nothing else checks it.
"""

import re
import unittest

from workflow_helpers import list_workflow_files, load_workflow, steps

SEPARATOR = re.compile(r"&&|\|\||[;|]")
INSTALL = re.compile(
    r"\s*(?:(?:if|then|else|elif|do|sudo|!|time)\s+)*npm\s+(?:install|i)\b(.*)"
)
EXACT = re.compile(r".+@\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?")


def npm_packages(script):
    """What the `npm install` commands in `script` name, their flags left out."""
    return [
        word
        for line in script.splitlines()
        for command in SEPARATOR.split(line.split("#")[0])
        if (install := INSTALL.fullmatch(command))
        for word in install[1].split()
        if not word.startswith("-")
    ]


class NpmInstallPins(unittest.TestCase):
    def test_every_package_has_an_exact_version(self):
        found = [
            (file, package)
            for file in list_workflow_files()
            for step in steps(load_workflow(file))
            for package in npm_packages(step.get("run", ""))
        ]
        self.assertTrue(found, "no workflow installs an npm package")
        for file, package in found:
            with self.subTest(workflow=file, package=package):
                self.assertRegex(package, rf"^{EXACT.pattern}$")

    def test_finds_the_packages_a_script_installs(self):
        for script, packages in (
            ("if npm install -g a@1.2.3; then", ["a@1.2.3"]),
            ("true && sudo npm i @s/b c@latest # d", ["@s/b", "c@latest"]),
            ('echo "npm install failed"', []),
            ("npm install", []),
        ):
            with self.subTest(script=script):
                self.assertEqual(npm_packages(script), packages)

    def test_a_tag_a_range_or_no_version_is_not_exact(self):
        for package in ("a", "@s/a", "a@latest", "a@^1.2.3", "a@1.2"):
            with self.subTest(package=package):
                self.assertIsNone(EXACT.fullmatch(package))


if __name__ == "__main__":
    unittest.main()
