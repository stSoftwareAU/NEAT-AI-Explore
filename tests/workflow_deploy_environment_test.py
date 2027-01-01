"""Tests that only `Develop` is published, through `production` (#688).

The `production` Environment holds the rule on which branch may publish, so a job
that isn't bound to it would skip the rule. Only the `deploy` job may publish or
request an OIDC token (#764).
"""

import re
import unittest

from workflow_helpers import (
    job_permissions,
    load_workflow,
    parse_workflow,
    steps,
    triggers,
)


def environment(workflow):
    """The Environment that the `deploy` job runs in, or `None`."""
    found = workflow.get("jobs", {}).get("deploy", {}).get("environment")
    return found.get("name") if isinstance(found, dict) else found


def permissions(workflow):
    """The token rights of each job, by the job's name."""
    return {
        name: job_permissions(workflow, job) for name, job in workflow["jobs"].items()
    }


class DeployEnvironment(unittest.TestCase):
    def setUp(self):
        self.workflow = load_workflow("deploy.yml")

    def test_the_deploy_job_runs_in_production(self):
        self.assertEqual(environment(self.workflow), "production")

    def test_reads_every_way_to_name_an_environment(self):
        for text, expected in (
            ("jobs: {deploy: {environment: production}}", "production"),
            ("jobs: {deploy: {environment: {name: production}}}", "production"),
            ("jobs: {deploy: {environment: {url: production}}}", None),
            ("jobs: {deploy: {env: {environment: production}}}", None),
            ("jobs: {publish: {environment: production}}", None),
            ("jobs: {deploy: {environment: null}}", None),
        ):
            with self.subTest(text=text):
                self.assertEqual(environment(parse_workflow(text)), expected)

    def test_runs_by_hand_or_when_develop_changes_what_it_publishes(self):
        scripts = "\n".join(step.get("run", "") for step in steps(self.workflow))
        used = re.findall(r"\bscripts/[\w.-]+\.py\b", scripts)
        self.assertTrue(used, "deploy.yml runs none of the repository's scripts")
        events = triggers(self.workflow)
        self.assertEqual(set(events), {"push", "workflow_dispatch"})
        self.assertIsNone(events["workflow_dispatch"])
        self.assertEqual(set(events["push"]), {"branches", "paths"})
        self.assertEqual(events["push"]["branches"], ["Develop"])
        self.assertEqual(
            set(events["push"]["paths"]),
            {"docs/**", "version.json", ".github/workflows/deploy.yml", *used},
        )

    def test_has_the_permissions_that_pages_needs_and_no_more(self):
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertEqual(
            permissions(self.workflow),
            {
                # It runs the repository's scripts, outside `production` (#764).
                "build": {"contents": "read", "pages": "read"},
                "deploy": {"pages": "write", "id-token": "write"},
            },
        )

    def test_reads_the_permissions_a_job_inherits(self):
        for text, expected in (
            ("{permissions: {pages: write}, jobs: {build: {}}}", {"pages": "write"}),
            (
                "{permissions: {pages: write}, jobs: {build: {permissions: {pages: read}}}}",
                {"pages": "read"},
            ),
            ("{permissions: {pages: write}, jobs: {build: {permissions: {}}}}", {}),
            ("{permissions: write-all, jobs: {build: {}}}", "write-all"),
            ("{jobs: {build: {}}}", None),
        ):
            with self.subTest(text=text):
                self.assertEqual(permissions(parse_workflow(text)), {"build": expected})

    def test_the_upload_and_the_deployment_are_separate_jobs(self):
        def jobs_using(action):
            return [
                name
                for name, job in self.workflow["jobs"].items()
                if any(s.get("uses", "").startswith(f"{action}@") for s in job["steps"])
            ]

        self.assertEqual(jobs_using("actions/upload-pages-artifact"), ["build"])
        self.assertEqual(jobs_using("actions/deploy-pages"), ["deploy"])
        self.assertEqual(self.workflow["jobs"]["deploy"]["needs"], "build")


if __name__ == "__main__":
    unittest.main()
