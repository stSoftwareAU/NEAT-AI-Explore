"""Tests for the version downgrade guard (#605).

`version.json` must never go backwards relative to the PR base branch. A merge
conflict that silently takes Develop's older token used to look like a
deliberate bump to the `CURRENT != BASE` skip logic in
`.github/workflows/semver-bump.yml`, so a downgrade shipped unnoticed.

They call the guard's real functions, and drive the real CLI against throwaway
git repositories.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_version_no_downgrade as guard  # noqa: E402

SCRIPT = Path(guard.__file__)
needs_git = unittest.skipUnless(shutil.which("git"), "needs git")


def git(cwd, *args):
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )


def develop_is_fetched():
    """False in a shallow CI checkout or an offline clone."""
    if not shutil.which("git"):
        return False
    found = git(REPO_ROOT, "rev-parse", "--verify", "--quiet", "origin/Develop")
    return found.returncode == 0


def run_cli(cwd, *args):
    """The guard's exit code and output when it runs inside `cwd`."""
    done = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout


class GuardFunctions(unittest.TestCase):
    def test_parse_accepts_plain_major_minor_patch_only(self):
        parse = guard.parse_package_semver
        self.assertEqual(parse("0.1.117"), (0, 1, 117))
        self.assertEqual(parse(" 1.2.3 "), (1, 2, 3))
        for bad in ("1.2", "v1.2.3", "1.2.3-beta.1", ""):
            self.assertIsNone(parse(bad), bad)

    def test_compare_orders_numerically_not_lexicographically(self):
        compare = guard.compare_package_semver
        self.assertGreater(compare("0.1.117", "0.1.9"), 0)
        self.assertLess(compare("0.2.0", "0.10.0"), 0)
        self.assertGreater(compare("1.0.0", "0.99.99"), 0)
        self.assertEqual(compare("0.1.117", "0.1.117"), 0)

    def test_compare_raises_on_an_unparseable_token(self):
        with self.assertRaisesRegex(
            ValueError, "invalid package semver: 1.2.3-rc1"
        ):
            guard.compare_package_semver("1.2.3-rc1", "1.2.3")

    def test_classify_labels_behind_equal_and_ahead(self):
        classify = guard.classify_version_change
        self.assertEqual(classify("0.1.116", "0.1.117"), "behind")
        self.assertEqual(classify("0.1.117", "0.1.117"), "equal")
        self.assertEqual(classify("0.1.118", "0.1.117"), "ahead")

    def test_check_rejects_a_version_behind_the_base(self):
        result = guard.check_version_no_downgrade("0.1.116", "0.1.117")
        self.assertIs(result["ok"], False)
        self.assertEqual(result["classification"], "behind")
        self.assertIn("0.1.116", result["message"])
        self.assertIn("0.1.117", result["message"])

    def test_check_accepts_equal_and_ahead_versions(self):
        for current, label in (("0.1.117", "equal"), ("0.2.0", "ahead")):
            result = guard.check_version_no_downgrade(current, "0.1.117")
            self.assertIs(result["ok"], True)
            self.assertEqual(result["classification"], label)

    def test_read_extracts_the_version_or_none_when_absent(self):
        read = guard.read_version_from_json
        self.assertEqual(read('{"version":"0.1.117"}'), "0.1.117")
        for bad in ("{}", '{"version":42}', "not json"):
            self.assertIsNone(read(bad), bad)


@needs_git
class GuardCli(unittest.TestCase):
    def make_repo(self, base_version, head_version):
        """A repository with `base_version` on Develop and the other checked out."""
        tmp = tempfile.TemporaryDirectory(prefix="version-guard-")
        self.addCleanup(tmp.cleanup)
        version_file = Path(tmp.name, "version.json")

        def commit(version, message):
            version_file.write_text(
                json.dumps({"version": version}, indent=2) + "\n",
                encoding="utf-8",
            )
            run("add", "version.json")
            # An unchanged version stages nothing.
            run("commit", "--quiet", "--allow-empty", "-m", message)

        def run(*args):
            done = git(tmp.name, *args)
            self.assertEqual(done.returncode, 0, done.stderr)

        run("init", "--quiet", "--initial-branch", "Develop")
        run("config", "user.email", "test@example.com")
        run("config", "user.name", "Test")
        commit(base_version, "base")
        run("checkout", "--quiet", "-b", "feature")
        commit(head_version, "head")
        return tmp.name

    def test_exits_1_when_the_version_is_behind_the_base(self):
        repo = self.make_repo("0.1.117", "0.1.116")
        code, output = run_cli(repo, "--base-ref", "Develop")
        self.assertEqual(code, 1, output)
        self.assertIn("behind", output)

    def test_exits_0_for_equal_and_ahead_versions(self):
        for head in ("0.1.117", "0.1.118", "0.2.0"):
            with self.subTest(head):
                repo = self.make_repo("0.1.117", head)
                code, output = run_cli(repo, "--base-ref", "Develop")
                self.assertEqual(code, 0, output)

    def test_names_the_ref_and_gits_cause_when_it_cannot_read_the_base(self):
        repo = self.make_repo("0.1.117", "0.1.117")
        for ref in ("NoSuchBranch", "origin/NoSuchBranch"):
            with self.subTest(ref):
                code, output = run_cli(repo, "--base-ref", ref)
                self.assertEqual(code, 2, output)
                self.assertIn(ref, output)
                self.assertIn("fatal:", output)

    def test_refuses_an_empty_base_ref(self):
        # Base equals head, so reading the index instead of a ref would pass.
        repo = self.make_repo("0.1.117", "0.1.117")
        self.assertEqual(run_cli(repo, "--base-ref", "Develop")[0], 0)
        self.assertEqual(run_cli(repo, "--base-ref", "")[0], 2)

    def test_rejects_an_unknown_flag(self):
        self.assertEqual(run_cli(REPO_ROOT, "--bogus")[0], 2)

    @unittest.skipUnless(develop_is_fetched(), "origin/Develop is not fetched")
    def test_this_repository_is_not_behind_develop(self):
        # The semver-bump workflow fetches it and enforces the same rule.
        code, output = run_cli(REPO_ROOT, "--base-ref", "origin/Develop")
        self.assertEqual(code, 0, output)


if __name__ == "__main__":
    unittest.main()
