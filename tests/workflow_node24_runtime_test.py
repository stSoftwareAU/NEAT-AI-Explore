"""Tests that the pinned actions run on Node.js 24, not the retired Node.js 20.

Every action is pinned to a commit (#190), so no tag can ever move it to a newer
runtime. GitHub set 16 September 2026 as the day its runners drop Node.js 20, and
an action still built for it stops working then.
"""

import unittest

from workflow_helpers import (
    collect_action_refs,
    list_workflow_files,
    load_workflow,
    steps,
)

# Each action with its Node.js 24 build, the only one a workflow may pin.
NODE_24 = {
    # v6.4.0 (#294)
    "actions/setup-node": "48b55a011bda9f5d6aeb4c2d9c7362e8dae4041e",
    # v6.0.0 (#295)
    "actions/configure-pages": "45bfe0192ca1faeb007ade9deae92b16b8254a0d",
    # v5.0.0 (#296)
    "actions/deploy-pages": "cd2ce8fcbc39b97be8ca5fce6e763baed58fa128",
    # v5.0.0 (#297)
    "actions/upload-pages-artifact": "fc324d3547104276b827a68afc52ff2a11cc49c9",
    # v5.0.0 (#299)
    "actions/dependency-review-action": "a1d282b36b6f3519aa1f3fc636f609c47dddb294",
    # v7.0.1 (#555)
    "actions/upload-artifact": "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a",
    # v8.1.1 (#556)
    "peter-evans/create-pull-request": "5f6978faf089d4d20b00c7766989d076bb2fc7f1",
}


class Node24Runtime(unittest.TestCase):
    def test_every_pin_is_the_node_24_build(self):
        for action, build in NODE_24.items():
            with self.subTest(action=action):
                refs = collect_action_refs(action)
                self.assertTrue(refs, "no workflow uses it")
                self.assertEqual([ref for ref in refs if ref[1] != build], [])

    def test_every_setup_node_step_names_one_node_release(self):
        """Not a range such as `24`, which moves without a PR (#690)."""
        checked = 0
        for file in list_workflow_files():
            for step in steps(load_workflow(file)):
                if step.get("uses", "").startswith("actions/setup-node@"):
                    checked += 1
                    with self.subTest(workflow=file):
                        version = str(step["with"]["node-version"])
                        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertGreater(checked, 0, "no workflow sets Node.js up")


if __name__ == "__main__":
    unittest.main()
