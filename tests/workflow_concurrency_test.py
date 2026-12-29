"""Tests for the workflow concurrency policy (#258).

A new commit on a pull request must cancel the runs of the older one. Without
that they keep a runner busy and leave a stale result in the Checks panel.
"""

import unittest

from workflow_helpers import list_workflow_files, load_workflow, triggers


class Concurrency(unittest.TestCase):
    def test_a_new_commit_cancels_the_older_runs(self):
        checked = 0
        for file in list_workflow_files():
            workflow = load_workflow(file)
            if "pull_request" not in triggers(workflow):
                continue
            checked += 1
            with self.subTest(workflow=file):
                concurrency = workflow["concurrency"]
                self.assertIn("github.workflow", concurrency["group"])
                self.assertIn("github.ref", concurrency["group"])
                self.assertIs(concurrency["cancel-in-progress"], True)
        self.assertGreater(checked, 0, "no workflow runs on pull requests")

    def test_pages_deploys_wait_for_each_other(self):
        self.assertEqual(
            load_workflow("deploy.yml")["concurrency"],
            {"group": "pages", "cancel-in-progress": False},
        )


if __name__ == "__main__":
    unittest.main()
