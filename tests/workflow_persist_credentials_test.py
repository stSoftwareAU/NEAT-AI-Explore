"""Tests that a checkout does not leave the job's token on disk (#588).

`actions/checkout` writes the token to `.git/config` unless it is told not to.
Any later step can read it there and act as the workflow, an injected script or
a compromised dependency included.
"""

import re
import unittest

from workflow_helpers import (
    checkout_steps,
    job_steps,
    list_workflow_files,
    load_workflow,
)

# Workflows that need the credential to stay, each with its reason.
EXEMPT = {
    "upgrade-dependencies.yml": "it pushes the weekly dependency bump",
}

# Jobs that check out through a NEAT-AI-core action, which drops the credential.
CORE_ACTIONS = {
    ("markdown-lint.yml", "markdownlint"): "markdown-lint",  # NEAT-AI-core#1079
    ("semgrep.yml", "semgrep"): "semgrep",  # NEAT-AI-core#1106
    ("gitleaks.yml", "gitleaks"): "gitleaks",  # NEAT-AI-core#1116
}


def checkouts():
    """`(file, job, keeps its credential)` for every checkout step."""
    return [
        (file, name, step.get("with", {}).get("persist-credentials") is not False)
        for file in list_workflow_files()
        for name, job in load_workflow(file)["jobs"].items()
        for step in checkout_steps(job)
    ]


class PersistCredentials(unittest.TestCase):
    def test_no_checkout_leaves_the_token_on_disk(self):
        guarded = [found for found in checkouts() if found[0] not in EXEMPT]
        self.assertTrue(guarded, "no workflow checks out")
        self.assertEqual([found for found in guarded if found[2]], [])

    def test_every_exempt_workflow_still_needs_its_exemption(self):
        keeps = {file for file, _, keeps_credential in checkouts() if keeps_credential}
        self.assertEqual(set(EXEMPT) - keeps, set())

    def test_jobs_that_call_a_core_action_leave_the_checkout_to_it(self):
        for (file, job), action in CORE_ACTIONS.items():
            with self.subTest(workflow=file):
                steps = job_steps(file, job)
                name = f"stSoftwareAU/NEAT-AI-core/.github/actions/{action}"
                pinned = re.compile(re.escape(name) + "@[0-9a-f]{40}")
                calls = [s for s in steps if pinned.fullmatch(s.get("uses", ""))]
                self.assertEqual(len(calls), 1)
                self.assertNotIn("checkout", calls[0].get("with", {}))
                self.assertEqual(checkout_steps({"steps": steps}), [])


if __name__ == "__main__":
    unittest.main()
