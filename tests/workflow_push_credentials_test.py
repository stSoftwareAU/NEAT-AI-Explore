"""Tests that CI writes only with short-lived, repository-scoped credentials (#762)."""

import re
import unittest

from workflow_helpers import (
    list_workflow_files,
    load_workflow,
    parse_workflow,
    triggers,
)

BOT_PUSH = "stsoftwareau/neat-ai-core/.github/actions/bot-push@"
APP_INPUTS = {
    "app-client-id": "ACTIONS_PUSH_APP_CLIENT_ID",
    "app-private-key": "ACTIONS_PUSH_APP_PRIVATE_KEY",
}
ALLOWED = {"GITHUB_TOKEN", *APP_INPUTS.values()}

# An unclosed `${{` is read to the end of the string.
EXPRESSION = re.compile(r"\$\{\{(.*?)(?:\}\}|\Z)", re.DOTALL)
SECRETS = re.compile(r"\bsecrets\b", re.IGNORECASE)
SECRET_NAME = re.compile(
    r"\s*(?:\.\s*([A-Za-z_][\w-]*)|\[\s*'([A-Za-z_][\w-]*)'\s*\])"
)


def expressions(node, key=None):
    """Every expression in the parsed `node`."""
    if isinstance(node, dict):
        for name, value in node.items():
            yield from expressions(value, name)
    elif isinstance(node, list):
        for value in node:
            yield from expressions(value)
    elif isinstance(node, str):
        # An `if` is an expression even without braces.
        yield from [node] if key == "if" else EXPRESSION.findall(node)


def bot_push_steps(job):
    return [
        step
        for step in job.get("steps", [])
        if step.get("uses", "").lower().startswith(BOT_PUSH)
    ]


def credential_findings(workflow):
    """What in `workflow` writes with, or reads, more than it should."""
    findings = []
    for expression in expressions(workflow):
        for use in SECRETS.finditer(expression):
            named = SECRET_NAME.match(expression, use.end())
            if not named:
                findings.append("reads secrets it does not name")
                continue
            name = (named[1] or named[2]).upper()
            if name not in ALLOWED:
                findings.append(f"reads {name}")
    for job in workflow.get("jobs", {}).values():
        if job.get("secrets") == "inherit":
            findings.append("inherits every secret")
        pushes = bot_push_steps(job)
        for step in pushes:
            inputs = {k.lower(): v for k, v in step.get("with", {}).items()}
            if "push-pat" in inputs:
                findings.append("gives bot-push a shared token")
            if str(inputs.get("allow-github-token", "true")).lower() != "false":
                findings.append("lets bot-push fall back to GITHUB_TOKEN")
            if any(
                "".join(str(inputs.get(name, "")).split())
                != f"${{{{secrets.{secret}}}}}"
                for name, secret in APP_INPUTS.items()
            ):
                findings.append("does not give bot-push the push App")
        permissions = job.get("permissions", workflow.get("permissions"))
        if pushes and permissions != {"contents": "read"}:
            findings.append("gives a bot-push job more than contents: read")
    return findings


GOOD = """
on: pull_request
jobs:
  bump:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Build
        env:
          TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: make
      - uses: stSoftwareAU/NEAT-AI-core/.github/actions/bot-push@abc
        with:
          app-client-id: ${{ secrets.ACTIONS_PUSH_APP_CLIENT_ID }}
          app-private-key: ${{ secrets.ACTIONS_PUSH_APP_PRIVATE_KEY }}
          allow-github-token: "false"
"""

TOKEN = "TOKEN: ${{ secrets.GITHUB_TOKEN }}"
FALLBACK = '          allow-github-token: "false"\n'
KEY = "app-private-key: ${{ secrets.ACTIONS_PUSH_APP_PRIVATE_KEY }}"
PERMISSIONS = "    permissions:\n      contents: read\n"

SHARED = "reads ACTIONS_PUSH"
UNNAMED = "reads secrets it does not name"
NO_APP = "does not give bot-push the push App"
FALLS_BACK = "lets bot-push fall back to GITHUB_TOKEN"
TOO_MUCH = "gives a bot-push job more than contents: read"

BAD = (
    (
        "push-pat",
        FALLBACK,
        FALLBACK + "          push-pat: ${{ secrets.ACTIONS_PUSH }}\n",
        [SHARED, "gives bot-push a shared token"],
    ),
    ("fallback by default", FALLBACK, "", [FALLS_BACK]),
    ("fallback allowed", '"false"', '"true"', [FALLS_BACK]),
    ("dotted", TOKEN, "TOKEN: ${{ secrets.ACTIONS_PUSH }}", [SHARED]),
    ("indexed", TOKEN, "TOKEN: ${{ secrets['ACTIONS_PUSH'] }}", [SHARED]),
    ("other case", TOKEN, "TOKEN: ${{ SECRETS.actions_push }}", [SHARED]),
    (
        "split over lines",
        TOKEN,
        "TOKEN: |\n            ${{\n              secrets.ACTIONS_PUSH\n"
        "            }}",
        [SHARED],
    ),
    (
        "bare if",
        "        run: make\n",
        "        run: make\n        if: secrets.ACTIONS_PUSH != ''\n",
        [SHARED],
    ),
    ("all of them", TOKEN, "TOKEN: ${{ toJSON(secrets) }}", [UNNAMED]),
    ("computed", TOKEN, "TOKEN: ${{ secrets[matrix.name] }}", [UNNAMED]),
    (
        "inherited",
        "jobs:\n",
        "jobs:\n  call:\n    uses: ./.github/workflows/x.yml\n"
        "    secrets: inherit\n",
        ["inherits every secret"],
    ),
    ("empty key", KEY, 'app-private-key: ""', [NO_APP]),
    ("no key", f"          {KEY}\n", "", [NO_APP]),
    ("writes", "contents: read", "contents: write", [TOO_MUCH]),
    ("default permissions", PERMISSIONS, "", [TOO_MUCH]),
    ("write-all", PERMISSIONS, "    permissions: write-all\n", [TOO_MUCH]),
)

LOOK_ALIKES = (
    ("prose", "run: make", "run: echo no secrets.ACTIONS_PUSH here"),
    ("the job's token", "GITHUB_TOKEN }}", "github_token }}"),
    ("YAML false", '"false"', "false"),
    ("comment", "jobs:\n", "# ${{ secrets.ACTIONS_PUSH }}\njobs:\n"),
)


class PushCredentials(unittest.TestCase):
    def findings(self, old="", new=""):
        """The findings for `GOOD` with `old` replaced by `new`."""
        text = GOOD
        if old:
            text = GOOD.replace(old, new, 1)
            self.assertNotEqual(text, GOOD)
        return credential_findings(parse_workflow(text))

    def test_every_workflow_complies(self):
        for file in list_workflow_files():
            with self.subTest(file):
                self.assertEqual(credential_findings(load_workflow(file)), [])

    def test_the_rule_reaches_the_version_bump_writer(self):
        writers = [
            file
            for file in list_workflow_files()
            if any(map(bot_push_steps, load_workflow(file)["jobs"].values()))
        ]
        self.assertEqual(writers, ["semver-bump.yml"])

    def test_finds_each_way_of_breaking_the_rule(self):
        self.assertEqual(self.findings(), [])
        for name, old, new, expected in BAD:
            with self.subTest(name):
                self.assertEqual(self.findings(old, new), expected)

    def test_passes_the_look_alikes(self):
        for name, old, new in LOOK_ALIKES:
            with self.subTest(name):
                self.assertEqual(self.findings(old, new), [])


class DownstreamChecks(unittest.TestCase):
    def test_start_again_on_a_push_to_the_pull_request(self):
        """Why an App token: a GITHUB_TOKEN push would start none of these."""
        checked = set()
        for file in list_workflow_files():
            events = triggers(load_workflow(file))
            if "pull_request" not in events:
                continue
            checked.add(file)
            with self.subTest(file):
                settings = events["pull_request"] or {}
                self.assertIn("synchronize", settings.get("types", ["synchronize"]))
        required = {
            "a11y.yml",
            "dependency-quarantine.yml",
            "dependency-review.yml",
            "gitleaks.yml",
            "markdown-lint.yml",
            "quality.yml",
            "semgrep.yml",
            "semver-bump.yml",
            "shellcheck.yml",
        }
        self.assertLessEqual(required, checked)


if __name__ == "__main__":
    unittest.main()
