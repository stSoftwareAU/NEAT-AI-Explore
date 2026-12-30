"""Tests that the CI gates run on milestone PRs (#588).

The PRs of a milestone go into its shared `milestone/<slug>` branch. In a branch
filter `*` stops at a `/`, so `branches: ["*"]` silently skips every one of them
and only the last PR, into the default branch, is checked.
"""

import re
import unittest

from workflow_helpers import list_workflow_files, load_workflow, triggers

MILESTONES = ("milestone/foo", "milestone/issue-497-fix")
BASES = ("Develop", "main", "feature-x")

# Every workflow that checks pull requests. One that loses its `pull_request`
# trigger, or goes, fails here until its line does too.
GATES = {
    "a11y.yml",
    "actionlint.yml",
    "bash-syntax.yml",
    "codeql.yml",
    "deno-pin-sync.yml",
    "deno-quality.yml",
    "dependency-audit.yml",
    "dependency-quarantine.yml",
    "dependency-review.yml",
    "gitleaks.yml",
    "markdown-lint.yml",
    "semgrep.yml",
    "semver-bump.yml",
    "shellcheck.yml",
}

# Workflows that run on fewer pull requests, with the bases they must run on.
FEWER = {
    # Scans PRs into Develop and into milestones (NEAT-AI-Discovery#2651).
    "codeql.yml": ("Develop", *MILESTONES),
    # The PR that ends a milestone raises the version, not the ones in it.
    "semver-bump.yml": ("Develop",),
}


def matches(pattern, branch):
    """Whether GitHub's branch filter `pattern` lets `branch` through."""
    if re.search(r"[?+!\[\]]", pattern):
        raise ValueError(f"branch filter '{pattern}' needs more than * and **")
    parts = (
        {"**": ".*", "*": "[^/]*"}.get(part, re.escape(part))
        for part in re.split(r"(\*\*|\*)", pattern)
    )
    return re.fullmatch("".join(parts), branch) is not None


class MilestoneBranches(unittest.TestCase):
    def test_every_gate_runs_on_them_and_on_ordinary_branches(self):
        gates = set()
        for file in list_workflow_files():
            events = triggers(load_workflow(file))
            if "pull_request" not in events:
                continue
            gates.add(file)
            patterns = events["pull_request"]["branches"]
            for branch in FEWER.get(file, BASES + MILESTONES):
                with self.subTest(workflow=file, branch=branch):
                    self.assertTrue(
                        any(matches(pattern, branch) for pattern in patterns),
                        f"no match in {patterns}",
                    )
        self.assertEqual(gates, GATES)

    def test_a_star_stops_at_a_slash_and_two_do_not(self):
        for pattern, branch, expected in (
            ("*", "Develop", True),
            ("*", "milestone/foo", False),
            ("milestone/*", "milestone/foo", True),
            ("milestone/*", "milestone/foo/bar", False),
            ("**", "milestone/foo/bar", True),
            ("release.1", "release-1", False),
        ):
            with self.subTest(pattern=pattern, branch=branch):
                self.assertEqual(matches(pattern, branch), expected)


if __name__ == "__main__":
    unittest.main()
