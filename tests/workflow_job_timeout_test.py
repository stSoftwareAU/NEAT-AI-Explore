"""Tests for the workflow job timeout policy (#257).

A job that hangs holds its runner for GitHub's default of six hours unless it
sets `timeout-minutes`. No job here needs more than an hour.
"""

import unittest

from workflow_helpers import list_workflow_files, load_workflow

MAX_MINUTES = 60


class JobTimeout(unittest.TestCase):
    def test_every_job_sets_one(self):
        checked = 0
        for file in list_workflow_files():
            for name, job in load_workflow(file)["jobs"].items():
                # GitHub rejects a timeout on a job that calls another
                # workflow. The jobs of that workflow set their own.
                if "uses" in job:
                    continue
                checked += 1
                with self.subTest(workflow=file, job=name):
                    minutes = job.get("timeout-minutes")
                    self.assertIsInstance(minutes, int, "timeout-minutes")
                    self.assertIn(minutes, range(1, MAX_MINUTES + 1))
        self.assertGreater(checked, 0, "no jobs found")


if __name__ == "__main__":
    unittest.main()
