"""Tests for the shared workflow reader (#588).

Every workflow policy test reads through it, so an empty list, a swallowed
error or a prefix that matches the wrong action would quietly disarm them all.
"""

import unittest

import yaml
from workflow_helpers import (
    checkout_steps,
    collect_action_refs,
    jobs_with_checkout,
    list_workflow_files,
    load_workflow,
    parse_workflow,
    steps,
    triggers,
)


class WorkflowHelpers(unittest.TestCase):
    def test_lists_the_workflows_sorted(self):
        files = list_workflow_files()
        self.assertIn("deno-quality.yml", files)
        self.assertEqual(files, sorted(files))
        for file in files:
            self.assertRegex(file, r"\.ya?ml$")

    def test_loads_a_real_workflow(self):
        workflow = load_workflow("deno-quality.yml")
        self.assertIn("quality", workflow["jobs"])
        self.assertIn("pull_request", triggers(workflow))

    def test_a_missing_workflow_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            load_workflow("no-such-workflow.yml")

    def test_text_that_is_not_yaml_is_an_error(self):
        for text in ("on: [push", "on: push\n  jobs: {}", "on: push\non: pull_request"):
            with self.subTest(text=text), self.assertRaises(yaml.YAMLError):
                parse_workflow(text)

    def test_only_true_and_false_are_yes_or_no(self):
        workflow = parse_workflow("on: push\nenv: {A: off, B: yes, C: false, D: True}")
        self.assertEqual(
            workflow,
            {"on": "push", "env": {"A": "off", "B": "yes", "C": False, "D": True}},
        )

    def test_triggers_are_read_in_all_three_forms(self):
        for text, expected in (
            ("on: push", {"push": None}),
            ("on: [push, pull_request]", {"push": None, "pull_request": None}),
            ("on: {push: {branches: [a]}}", {"push": {"branches": ["a"]}}),
        ):
            with self.subTest(text=text):
                self.assertEqual(triggers(parse_workflow(text)), expected)

    def test_steps_come_from_every_job(self):
        one, two = {"run": "one"}, {"run": "two"}
        jobs = {"a": {"steps": [one]}, "b": {"uses": "x/y@abc"}, "c": {"steps": [two]}}
        self.assertEqual(steps({"jobs": jobs}), [one, two])

    def test_checkout_steps_are_only_those(self):
        first = {"uses": "actions/checkout@abc", "with": {"persist-credentials": False}}
        last = {"uses": "actions/checkout@abc"}
        others = [{"uses": "actions/setup-node@def"}, {"run": "echo hi"}]
        self.assertEqual(
            checkout_steps({"steps": [first, *others, last]}), [first, last]
        )
        self.assertEqual(checkout_steps({}), [])
        self.assertEqual(checkout_steps({"steps": []}), [])

    def test_names_only_the_jobs_that_check_out(self):
        jobs = {
            "build": {"steps": [{"uses": "actions/checkout@abc"}]},
            "notify": {"steps": [{"run": "echo done"}]},
        }
        self.assertEqual(jobs_with_checkout({"jobs": jobs}), ["build"])

    def test_action_refs_match_the_whole_name(self):
        artifact = {ref for _, ref in collect_action_refs("actions/upload-artifact")}
        pages = {ref for _, ref in collect_action_refs("actions/upload-pages-artifact")}
        self.assertTrue(artifact)
        self.assertTrue(pages)
        self.assertFalse(artifact & pages)

    def test_an_unused_action_has_no_refs(self):
        self.assertEqual(collect_action_refs("acme/not-used"), [])


if __name__ == "__main__":
    unittest.main()
