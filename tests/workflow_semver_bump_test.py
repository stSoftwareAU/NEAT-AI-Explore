"""Tests for the scripts in `semver-bump.yml`, each run as the job runs it (#702)."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from workflow_helpers import (
    git,
    job_steps,
    load_workflow,
    run_script,
    step_script,
    triggers,
)

GUARD = Path("scripts") / "check_version_no_downgrade.py"
ROOT = Path(__file__).resolve().parent.parent


def version_json(version):
    return json.dumps({"version": version}) + "\n"


class SemverBump(unittest.TestCase):
    def clone(self, base, head):
        """A clone whose branch holds `head`, and `Develop` at its origin `base`."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        origin, repo = Path(tmp.name, "origin"), Path(tmp.name, "repo")
        origin.mkdir()
        git(origin, "init", "--quiet", "--initial-branch", "Develop")
        (origin / "version.json").write_text(base, encoding="utf-8")
        git(origin, "add", "version.json")
        git(origin, "commit", "--quiet", "-m", "base")
        git(origin, "clone", "--quiet", str(origin), str(repo))
        git(repo, "checkout", "--quiet", "-b", "feature")
        (repo / "version.json").write_text(head, encoding="utf-8")
        git(repo, "commit", "--quiet", "--allow-empty", "-am", "head")
        return repo

    def run_step(self, name, repo, **env):
        script = step_script("semver-bump.yml", "update-version", name)
        return run_script(script, repo, **env)

    def test_asks_for_a_bump_only_when_the_versions_are_equal(self):
        same, other = version_json("0.1.9"), version_json("0.2.0")
        for name, base, head, expected in (
            ("equal", same, same, "needs_update=true\nbase_version=0.1.9\n"),
            ("changed", same, other, "needs_update=false\n"),
            ("unreadable base", "not json\n", same, "needs_update=false\n"),
        ):
            with self.subTest(name):
                repo = self.clone(base, head)
                output = repo.parent / "output"
                code, log = self.run_step(
                    "Check Version Update",
                    repo,
                    BASE_REF="Develop",
                    RUNNER_TEMP=repo.parent,
                    GITHUB_OUTPUT=output,
                )
                self.assertEqual(code, 0, log)
                self.assertEqual(output.read_text(encoding="utf-8"), expected)

    def test_raises_the_patch_and_keeps_the_rest(self):
        before = '{\n  "version": "0.1.9",\n  "note": "é"\n}\n'
        repo = self.clone(before, before)
        code, log = self.run_step("Update Patch Version", repo, BASE_VERSION="0.1.9")
        self.assertEqual(code, 0, log)
        after = (repo / "version.json").read_text(encoding="utf-8")
        self.assertEqual(after, before.replace("0.1.9", "0.1.10"))

    def test_refuses_a_version_behind_the_base(self):
        for head, expected in (("0.1.8", 1), ("0.1.9", 0)):
            with self.subTest(head=head):
                repo = self.clone(version_json("0.1.9"), version_json(head))
                (repo / GUARD).parent.mkdir()
                shutil.copy(ROOT / GUARD, repo / GUARD)
                code, log = self.run_step(
                    "Reject Version Downgrade", repo, BASE_REF="Develop"
                )
                self.assertEqual(code, expected, log)

    def test_leaves_the_push_to_the_core_action(self):
        """That action fails when the push does (NEAT-AI-core#1105)."""
        steps = job_steps("semver-bump.yml", "update-version")
        action = "stSoftwareAU/NEAT-AI-core/.github/actions/bot-push@"
        pushes = [s for s in steps if s.get("uses", "").startswith(action)]
        self.assertEqual([s["with"]["add-paths"] for s in pushes], ["version.json"])
        for step in steps:
            self.assertNotIn("git push", step.get("run", ""))

    def test_reads_the_push_app_secrets_only_for_the_core_action(self):
        """A step of this job that reads a secret widens who can see it."""
        steps = job_steps("semver-bump.yml", "update-version")
        readers = [s.get("name") for s in steps if "secrets." in json.dumps(s)]
        self.assertEqual(readers, ["Commit and push the version bump"])

    def test_names_the_push_app_secrets_when_the_push_fails(self):
        steps = job_steps("semver-bump.yml", "update-version")
        names = [step.get("name") for step in steps]
        push = names.index("Commit and push the version bump")
        explain = names.index("Explain a push that failed")
        self.assertLess(push, explain)
        self.assertNotIn("continue-on-error", steps[push])
        self.assertEqual(
            steps[explain]["if"],
            f"failure() && steps.{steps[push]['id']}.outcome == 'failure'",
        )
        repo = self.clone(version_json("0.1.9"), version_json("0.1.9"))
        code, log = self.run_step("Explain a push that failed", repo)
        self.assertEqual(code, 0, log)
        self.assertIn("::error ", log)
        self.assertIn("ACTIONS_PUSH_APP_CLIENT_ID", log)
        self.assertIn("ACTIONS_PUSH_APP_PRIVATE_KEY", log)

    def test_starts_by_itself_on_every_push_to_a_pull_request(self):
        workflow = load_workflow("semver-bump.yml")
        events = triggers(workflow)
        self.assertEqual(list(events), ["pull_request"])
        self.assertEqual(
            set(events["pull_request"]["types"]),
            {"opened", "synchronize", "reopened", "ready_for_review"},
        )
        # An environment could hold the job for approval.
        self.assertNotIn("environment", workflow["jobs"]["update-version"])


if __name__ == "__main__":
    unittest.main()
