"""Refuse `version.json` downgrades relative to the PR base branch (#605).

Why:
- `.github/workflows/semver-bump.yml` auto-patch-bumps a PR whose version
  equals the base, and skips when it differs. A merge conflict that takes
  Develop's *older* `version.json` therefore looked like a deliberate bump
  and shipped a downgrade unnoticed.
- Sibling rebuilds key off the published version, so a version that goes
  backwards is a silent, downstream-visible fault.

Behaviour:
- head version behind the base ref  -> exit 1 (loud CI failure)
- head version equal to the base    -> exit 0 (the workflow may auto-bump)
- head version ahead of the base    -> exit 0 (accepted, no further bump)
- version unreadable / unparseable  -> exit 2 (never silently pass)

Usage (from the repository root):
  python3 scripts/check_version_no_downgrade.py [--base-ref origin/Develop] \
    [--file version.json]
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_BASE_REF = "origin/Develop"
DEFAULT_FILE = "version.json"


def parse_package_semver(version):
    """Parse a plain `MAJOR.MINOR.PATCH` token into numeric parts, or None."""
    # [0-9] rather than \d, which also matches other scripts' digits.
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", version.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def compare_package_semver(a, b):
    """Compare two plain semver tokens numerically.

    Negative when `a < b`, zero when equal, positive when `a > b`. Raises
    ValueError when either token is not a plain `MAJOR.MINOR.PATCH` string.
    """
    parsed_a = parse_package_semver(a)
    parsed_b = parse_package_semver(b)
    if parsed_a is None:
        raise ValueError(f"invalid package semver: {a}")
    if parsed_b is None:
        raise ValueError(f"invalid package semver: {b}")
    return (parsed_a > parsed_b) - (parsed_a < parsed_b)


def classify_version_change(current, base):
    """Classify `current` relative to `base`: behind, equal or ahead."""
    order = compare_package_semver(current, base)
    if order < 0:
        return "behind"
    if order > 0:
        return "ahead"
    return "equal"


def check_version_no_downgrade(current, base):
    """Compare a head version against its base, with a readable message."""
    classification = classify_version_change(current, base)
    if classification == "behind":
        return {
            "ok": False,
            "classification": classification,
            "message": (
                f"version.json {current} is behind the base version {base}; "
                "package versions must never go backwards. Bump past the base "
                "(this usually means a merge conflict took the base branch's "
                "older version.json)."
            ),
        }
    if classification == "equal":
        message = (
            f"version.json {current} matches the base version; "
            "a patch bump may be applied."
        )
    else:
        message = f"version.json {current} is ahead of the base version {base}."
    return {"ok": True, "classification": classification, "message": message}


def read_version_from_json(text):
    """Extract the `version` string from `version.json` text, or None."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    version = data.get("version")
    return version if isinstance(version, str) else None


def read_version_at_ref(ref, file):
    """Read `<ref>:<file>` via git, or None when the ref or path is unavailable."""
    try:
        # stderr is not captured, so git's own reason reaches the CI log.
        out = subprocess.run(
            ["git", "show", f"{ref}:{file}"],
            stdout=subprocess.PIPE,
            check=False,
        )
    except OSError as error:
        print(f"Cannot run git: {error}", file=sys.stderr)
        return None
    if out.returncode != 0:
        return None
    return read_version_from_json(out.stdout.decode("utf-8", errors="replace"))


def _non_empty(value):
    # An empty ref would make git read the index and compare the version to itself.
    if not value:
        raise argparse.ArgumentTypeError("must not be empty")
    return value


def main(argv):
    """Run the guard. Exit code: 0 pass, 1 downgrade, 2 could not evaluate."""
    parser = argparse.ArgumentParser(
        prog="check_version_no_downgrade.py",
        add_help=False,
        allow_abbrev=False,
    )
    parser.add_argument("--base-ref", type=_non_empty, default=DEFAULT_BASE_REF)
    parser.add_argument("--file", type=_non_empty, default=DEFAULT_FILE)
    try:
        options = parser.parse_args(argv)
    except SystemExit as error:
        return error.code

    try:
        current_text = Path(options.file).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        print(f"Cannot read {options.file}: {error}", file=sys.stderr)
        return 2

    current = read_version_from_json(current_text)
    if current is None:
        print(f'{options.file} has no string "version" field', file=sys.stderr)
        return 2

    base = read_version_at_ref(options.base_ref, options.file)
    if base is None:
        print(
            f"Cannot read {options.file} at {options.base_ref}; refusing to "
            "pass the downgrade guard without a base version to compare "
            "against.",
            file=sys.stderr,
        )
        return 2

    try:
        result = check_version_no_downgrade(current, base)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2

    if not result["ok"]:
        print(f"::error::{result['message']}", file=sys.stderr)
        return 1
    print(result["message"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
