"""Tests which token opens the automated pull requests (#344).

GitHub starts no workflow for a pull request that `GITHUB_TOKEN` opened, so none
of its checks would run. The organisation's own token comes first, and
`GITHUB_TOKEN` only stands in when that is not set.
"""

import unittest

from workflow_helpers import list_workflow_files, load_workflow, steps


class PrCreatorToken(unittest.TestCase):
    def test_the_organisation_token_comes_first(self):
        tokens = {
            file: step["with"].get("token")
            for file in list_workflow_files()
            for step in steps(load_workflow(file))
            if step.get("uses", "").startswith("peter-evans/create-pull-request@")
        }
        self.assertTrue(tokens, "no workflow opens a pull request")
        expected = "${{ secrets.ACTIONS_PUSH || secrets.GITHUB_TOKEN }}"
        self.assertEqual(tokens, dict.fromkeys(tokens, expected))


if __name__ == "__main__":
    unittest.main()
