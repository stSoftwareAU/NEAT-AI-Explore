"""Tests for the `set` lines that open two multi-line `run:` steps (#557).

GitHub runs a step under `bash -e`, without `pipefail`, `-u` or `-E`. A failing
`wget` in `wget ... | sudo gpg --dearmor ...` is then hidden by the command after
it, and shows up later as a confusing apt signature error. These tests run the
opening lines of the step and look at the options that are really on.
"""

import itertools
import subprocess
import unittest

from workflow_helpers import load_workflow

REQUIRED = {"errexit", "errtrace", "nounset", "pipefail"}


def opening_set_lines(script):
    """The `set` lines of `script` that come before its first other command."""
    lines = (line.strip() for line in script.splitlines())
    commands = (line for line in lines if line and not line.startswith("#"))
    return list(itertools.takewhile(lambda line: line.startswith("set "), commands))


def options_after(lines):
    """The shell options that are on after `lines` run the way GitHub does."""
    done = subprocess.run(
        ["bash", "-e", "-c", "\n".join([*lines, "set -o"])],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    states = (line.split() for line in done.stdout.splitlines())
    return {name for name, state in states if state == "on"}


class RunPrologue(unittest.TestCase):
    def test_a_failing_command_stops_the_step(self):
        for file, job, name in (
            ("a11y.yml", "a11y", "Install system Chrome"),
            ("semver-bump.yml", "update-version", "Update Patch Version"),
        ):
            with self.subTest(workflow=file, step=name):
                steps = load_workflow(file)["jobs"][job]["steps"]
                [script] = [step["run"] for step in steps if step.get("name") == name]
                self.assertLessEqual(REQUIRED, options_after(opening_set_lines(script)))


if __name__ == "__main__":
    unittest.main()
