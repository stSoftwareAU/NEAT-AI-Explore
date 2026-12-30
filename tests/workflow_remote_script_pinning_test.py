"""Tests that a workflow runs no downloaded script it has not checked (#618).

`actionlint.yml` used to fetch an install script by tag and run it. A tag can be
moved, so the runner would have run whatever it pointed at that day. A script
that is fetched and run is trusted as much as an action, so it is held to the
same rule: an address with a commit in it, and a checksum pinned here.
"""

import re
import unittest

from workflow_helpers import list_workflow_files, load_workflow, steps

RAW_URL = re.compile(
    r"raw\.githubusercontent\.com/[^/\s\"']+/[^/\s\"']+/([^/\s\"']+)/[^\s\"']+"
)
DOWNLOAD = re.compile(r"\b(?:curl\b[^\n]*?\s-o|wget\b[^\n]*?\s-O)\s+([^\s\"']+)")
PIPED_DOWNLOAD = re.compile(r"\b(?:curl|wget)\b[^\n|]*\|[^\n|]*\b(?:ba)?sh\b")
COMMENT = re.compile(r"^\s*#.*$", re.MULTILINE)
CHECKSUM = re.compile(r"\bsha256sum\b[^\n]*\s-c\b")

# `sh` or `bash` where a command can start, its flags, and the script it is given.
# Without `[ \t]` in place of `\s`, a line that ends in `install.bash` would count
# as a shell, and take the command on the next line as its script.
SHELL = re.compile(
    r"(?:^|[;|&]|\s)[ \t]*(?:[^\s;|&]*/)?(?:ba)?sh[ \t]+(?:-\S+[ \t]+)*"
    r"[\"']?([^\s\"';|&]+)",
    re.MULTILINE,
)

# What `actionlint.yml` ran before #618, word for word.
UNVERIFIED_INSTALL = """set -euo pipefail
curl -fsSL "$SCRIPT_URL" -o download-actionlint.bash
bash download-actionlint.bash "$ACTIONLINT_VERSION"
echo "$PWD" >> "$GITHUB_PATH"
"""


def strings(node):
    """Every piece of text in a parsed workflow. Comments are not in it."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, (dict, list)):
        for value in node.values() if isinstance(node, dict) else node:
            yield from strings(value)


def executed_downloads(script):
    """The files that `script` downloads and then runs with a shell."""
    ran = [match[1] for match in SHELL.finditer(script)]
    return [
        file
        for file in DOWNLOAD.findall(script)
        if any(target.startswith(file) for target in ran)
    ]


def scripts():
    """`(file, script)` for every `run:` step, without its comment lines."""
    return [
        (file, COMMENT.sub("", step["run"]))
        for file in list_workflow_files()
        for step in steps(load_workflow(file))
        if "run" in step
    ]


class RemoteScripts(unittest.TestCase):
    def test_every_raw_github_address_names_a_commit(self):
        refs = [
            (file, match[0], match[1])
            for file in list_workflow_files()
            for text in strings(load_workflow(file))
            for match in RAW_URL.finditer(text)
        ]
        self.assertTrue(refs, "no workflow reads a raw file from GitHub")
        for file, url, ref in refs:
            with self.subTest(workflow=file, url=url):
                self.assertRegex(ref, r"^[0-9a-f]{40}$")

    def test_no_download_is_piped_into_a_shell(self):
        piped = [found for found in scripts() if PIPED_DOWNLOAD.search(found[1])]
        self.assertEqual(piped, [])

    def test_every_download_that_runs_has_its_checksum_checked(self):
        found = [found for found in scripts() if executed_downloads(found[1])]
        self.assertTrue(found, "no workflow runs a downloaded script")
        for file, script in found:
            with self.subTest(workflow=file):
                self.assertRegex(script, CHECKSUM)

    def test_the_actionlint_install_checks_against_a_pinned_checksum(self):
        install = next(
            step
            for step in steps(load_workflow("actionlint.yml"))
            if executed_downloads(step.get("run", ""))
        )
        self.assertRegex(install["env"]["SCRIPT_URL"], RAW_URL)
        self.assertRegex(install["env"]["SCRIPT_SHA256"], r"^[0-9a-f]{64}$")
        self.assertRegex(install["run"], r"\$\{?SCRIPT_SHA256\b")


class Detection(unittest.TestCase):
    """The patterns above, which would pass every workflow if they missed."""

    def test_finds_the_old_unverified_install(self):
        self.assertEqual(
            executed_downloads(UNVERIFIED_INSTALL), ["download-actionlint.bash"]
        )
        self.assertNotRegex(UNVERIFIED_INSTALL, CHECKSUM)
        self.assertNotRegex(UNVERIFIED_INSTALL, PIPED_DOWNLOAD)

    def test_tells_a_script_that_runs_from_one_that_does_not(self):
        for script, runs in (
            ("bash i.sh", True),
            ("  bash -x i.sh", True),
            ("sh i.sh --version 1.2.3", True),
            ("/bin/bash i.sh", True),
            ("true && bash i.sh", True),
            # A file whose name ends in `sh` is not a shell.
            ("cp i.sh /tmp/i.sh", False),
            ("./i.sh", False),
            ("", False),
        ):
            with self.subTest(script=script):
                found = executed_downloads(f"curl -o i.sh URL\n{script}")
                self.assertEqual(found, ["i.sh"] if runs else [])

    def test_finds_what_curl_and_wget_download(self):
        for script, files in (
            ('curl -fsSL "$URL" -o i.sh', ["i.sh"]),
            ("wget -q -O i.sh https://example.test/i.sh", ["i.sh"]),
            ("echo nothing", []),
        ):
            with self.subTest(script=script):
                self.assertEqual(DOWNLOAD.findall(script), files)
        self.assertRegex("curl -s https://example.test/i.sh | bash", PIPED_DOWNLOAD)


if __name__ == "__main__":
    unittest.main()
