"""Read the workflows in `.github/workflows/` for the workflow policy tests.

`tests/workflow_helpers.ts` does the same for the policy tests that are still
in TypeScript, and goes with the last of them (#704).
"""

import re
from pathlib import Path

import yaml

WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / ".github" / "workflows"


class _Loader(yaml.SafeLoader):
    """YAML as GitHub reads it.

    PyYAML follows YAML 1.1, where `on` is a boolean and a repeated key quietly
    wins over the first one.
    """

    yaml_implicit_resolvers = {
        first: [entry for entry in entries if entry[0] != "tag:yaml.org,2002:bool"]
        for first, entries in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            if key.value in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"'{key.value}' is given twice", key.start_mark
                )
            seen.add(key.value)
        return super().construct_mapping(node, deep)


_Loader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile("^(?:true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)


def list_workflow_files():
    """The names of the workflow files, sorted."""
    return sorted(
        path.name
        for path in WORKFLOWS_DIR.iterdir()
        if path.is_file() and path.suffix in (".yml", ".yaml")
    )


def parse_workflow(text):
    """The workflow in `text`. Raises `yaml.YAMLError` when it is not YAML."""
    return yaml.load(text, Loader=_Loader)  # noqa: S506 - a SafeLoader


def load_workflow(name):
    """The parsed workflow `name`. Raises when it is missing or is not YAML."""
    return parse_workflow((WORKFLOWS_DIR / name).read_text(encoding="utf-8"))


def triggers(workflow):
    """The events that start `workflow`, each with its settings or `None`."""
    events = workflow["on"]
    if isinstance(events, str):
        events = [events]
    return events if isinstance(events, dict) else dict.fromkeys(events)


def steps(workflow):
    """Every step of every job in `workflow`."""
    return [
        step
        for job in workflow.get("jobs", {}).values()
        for step in job.get("steps", [])
    ]


def _uses(step, action):
    # The `@` keeps `actions/upload-artifact` apart from longer names.
    return step.get("uses", "").startswith(f"{action}@")


def checkout_steps(job):
    """The `actions/checkout` steps in `job`."""
    return [step for step in job.get("steps", []) if _uses(step, "actions/checkout")]


def jobs_with_checkout(workflow):
    """The names of the jobs in `workflow` that check out."""
    return [name for name, job in workflow["jobs"].items() if checkout_steps(job)]


def collect_action_refs(action):
    """`(file, ref)` for every `<action>@<ref>` in the workflows."""
    return [
        (file, step["uses"].split("@")[1])
        for file in list_workflow_files()
        for step in steps(load_workflow(file))
        if _uses(step, action)
    ]
