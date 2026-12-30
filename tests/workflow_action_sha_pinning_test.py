"""Tests that every action a workflow uses is pinned to one commit (#190, #293).

A tag such as `@v4` can be moved to a malicious commit by whoever takes over the
action. A pin that differs between workflows leaves some of them on an old build,
which is how a few stayed on Node.js 20 after the rest had moved.
"""

import unittest

from workflow_helpers import (
    collect_action_refs,
    list_workflow_files,
    load_workflow,
    steps,
)


class ActionPins(unittest.TestCase):
    def test_every_action_is_pinned_to_a_commit(self):
        checked = 0
        for file in list_workflow_files():
            workflow = load_workflow(file)
            # A job that calls a reusable workflow has its own `uses`.
            for user in (*workflow["jobs"].values(), *steps(workflow)):
                if "uses" in user:
                    checked += 1
                    with self.subTest(workflow=file, uses=user["uses"]):
                        self.assertRegex(user["uses"], r"^[^@]+@[0-9a-f]{40}$")
        self.assertGreater(checked, 0, "no workflow uses an action")

    def test_every_checkout_is_the_same_commit(self):
        refs = collect_action_refs("actions/checkout")
        self.assertEqual(len({ref for _, ref in refs}), 1, refs)


if __name__ == "__main__":
    unittest.main()
