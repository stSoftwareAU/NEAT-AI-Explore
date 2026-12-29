"""No workflow may filter its `pull_request` trigger by path (#658, #678).

GitHub never reports a required check whose workflow it skips, so the PR waits
on "Expected" forever. The rulesets that say which checks are required change
often, so this holds for every workflow. One that only needs to act on some
files skips the work inside the job instead, as `a11y.yml` does (#652). Filters
on other triggers, such as the `push` filter of `deploy.yml`, are fine.
"""

import unittest

from workflow_helpers import list_workflow_files, load_workflow, triggers


class PullRequestPathsFilter(unittest.TestCase):
    def test_no_workflow_has_one(self):
        files = list_workflow_files()
        self.assertTrue(files)
        for file in files:
            events = triggers(load_workflow(file))
            for event in ("pull_request", "pull_request_target"):
                with self.subTest(workflow=file, event=event):
                    settings = events.get(event) or {}
                    self.assertNotIn("paths", settings)
                    self.assertNotIn("paths-ignore", settings)


if __name__ == "__main__":
    unittest.main()
