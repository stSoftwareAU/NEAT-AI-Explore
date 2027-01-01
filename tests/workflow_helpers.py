"""Read the workflows in `.github/workflows/` for the workflow policy tests."""

import os
import re
import subprocess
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


def job_permissions(workflow, job):
    """The token rights of the parsed `job`. Its own replace the workflow's."""
    return job.get("permissions", workflow.get("permissions"))


def _uses(step, action):
    # The `@` keeps `actions/upload-artifact` apart from longer names.
    return step.get("uses", "").startswith(f"{action}@")


def checkout_steps(job):
    """The `actions/checkout` steps in `job`."""
    return [step for step in job.get("steps", []) if _uses(step, "actions/checkout")]


def collect_action_refs(action):
    """`(file, ref)` for every `<action>@<ref>` in the workflows."""
    return [
        (file, step["uses"].split("@")[1])
        for file in list_workflow_files()
        for step in steps(load_workflow(file))
        if _uses(step, action)
    ]


def job_steps(file, job):
    """The steps of `job` in the workflow `file`."""
    return load_workflow(file)["jobs"][job]["steps"]


def step_script(file, job, name):
    """What the step called `name` runs."""
    scripts = [step["run"] for step in job_steps(file, job) if step.get("name") == name]
    if len(scripts) != 1:
        raise LookupError(f"{file}: {len(scripts)} steps are called {name!r}")
    return scripts[0]


def run_script(script, cwd, **env):
    """The exit code and output of a step's `script`, run as GitHub runs it."""
    done = subprocess.run(
        ["bash", "-e", "-c", script],
        cwd=cwd,
        env={**os.environ, **{key: str(value) for key, value in env.items()}},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout


def git(cwd, *arguments):
    """Run git in a test's own repository. Raises when git fails."""
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, *arguments], cwd=cwd, check=True)
