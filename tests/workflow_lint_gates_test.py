"""Tests that the lint workflows run their linter, on pull requests only.

Workflow regressions, bash syntax errors and ShellCheck findings used to land
unnoticed, as no CI step looked for them (#292, #479, #480). Running the same
check again after the merge only costs runner time, and can turn the default
branch red for a check that has passed (#453, #454).

Their job timeouts, concurrency groups and checkout credentials are checked with
those of every other workflow, in `workflow_job_timeout_test.py`,
`workflow_concurrency_test.py` and `workflow_persist_credentials_test.py`.
"""

import unittest

from workflow_helpers import load_workflow, steps, triggers

# Each lint workflow with what one of its `run:` steps must call.
RUNS = {
    "actionlint.yml": r"\bactionlint\b",
    "bash-syntax.yml": r"\bquality/bash_syntax\.sh\b",
    "shellcheck.yml": r"\bquality/shellcheck\.sh\b",
}
# `markdown-lint.yml` calls NEAT-AI-core's action instead of a command.
LINTERS = [*RUNS, "markdown-lint.yml"]


class LintGates(unittest.TestCase):
    def test_each_runs_its_linter(self):
        for file, command in RUNS.items():
            with self.subTest(workflow=file):
                scripts = [step.get("run", "") for step in steps(load_workflow(file))]
                self.assertRegex("\n".join(scripts), command)

    def test_each_runs_on_pull_requests(self):
        for file in LINTERS:
            with self.subTest(workflow=file):
                self.assertIn("pull_request", triggers(load_workflow(file)))

    def test_none_runs_again_after_the_merge(self):
        for file in LINTERS:
            with self.subTest(workflow=file):
                push = triggers(load_workflow(file)).get("push") or {}
                self.assertNotIn("Develop", push.get("branches", []))


if __name__ == "__main__":
    unittest.main()
