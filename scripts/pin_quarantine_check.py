#!/usr/bin/env python3
"""Refuse a pinned tool or browser library that was released too recently (#736).

The pins are in `quality/tools.json` and `docs/vendor/manifest.json`. Each has
the date of its release, which is reviewed with the pin. This does not ask the
publisher. A malicious release is often withdrawn within hours, so a pin has to
be VIBE_BUMP_QUARANTINE_HOURS old (24 when that is not set). The hours count
from the end of the release date in UTC, as the time of day is not known.

Usage (from anywhere):

    python3 scripts/pin_quarantine_check.py

0 hours lets a release of today through, for an emergency (see SECURITY.md).

Exit code: 0 pass, 1 a pin is too young or incomplete, 2 the window cannot be
read.
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from vendored_libraries import release_date  # noqa: E402

WINDOW = "VIBE_BUMP_QUARANTINE_HOURS"

# A pin's name, its fields, and the name that its file gives the release date.
Pin = tuple[str, object, str]


def parse_window(raw: str | None) -> timedelta:
    """The window in hours. An empty value is not set."""
    text = (raw or "").strip() or "24"
    try:
        hours = float(text)
        if math.isfinite(hours) and hours >= 0:
            return timedelta(hours=hours)
    except (ValueError, OverflowError):
        pass
    raise ValueError(f"{WINDOW} must be a number of hours, 0 or more, not {raw!r}")


def read_pins(root: Path) -> Iterator[Pin]:
    """Every pin in the two files. Raises when one does not hold any."""
    tools = json.loads((root / "quality" / "tools.json").read_text("utf-8"))
    manifest = json.loads((root / "docs/vendor/manifest.json").read_text("utf-8"))
    if not isinstance(tools, dict) or not tools:
        raise ValueError("quality/tools.json has no tools")
    if not isinstance(manifest, dict) or not isinstance(
        manifest.get("libraries"), list
    ):
        raise ValueError("docs/vendor/manifest.json has no list of libraries")
    for name, entry in tools.items():
        yield name, entry, "released"
    for entry in manifest["libraries"]:
        name = entry.get("file") if isinstance(entry, dict) else None
        yield str(name or "docs/vendor/manifest.json"), entry, "releaseDate"


def problem(pin: Pin, window: timedelta, now: datetime) -> str | None:
    """Why a pin is refused, or None."""
    _, entry, date_field = pin
    fields = entry if isinstance(entry, dict) else {}
    for field in ("version", "sha256", date_field):
        if not isinstance(fields.get(field), str) or not fields[field].strip():
            return f'no "{field}"'
    text = fields[date_field]
    day = release_date(text)
    if day is None:
        return f'"{date_field}" must be YYYY-MM-DD, not {text}'
    old_enough = day.replace(tzinfo=timezone.utc) + timedelta(days=1) + window
    if window and now < old_enough:
        return (
            f"{fields['version']} was released on {text}, which is too recent."
            f" It can be used from {old_enough:%Y-%m-%d %H:%M} UTC"
        )
    return None


def main() -> int:
    try:
        window = parse_window(os.environ.get(WINDOW))
    except ValueError as error:
        print(f"pin_quarantine_check: {error}", file=sys.stderr)
        return 2
    try:
        pins = list(read_pins(ROOT))
    except (OSError, ValueError) as error:
        print(f"pin_quarantine_check: {error}", file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc)
    found = [(pin[0], problem(pin, window, now)) for pin in pins]
    refused = [f"{name}: {why}" for name, why in found if why]
    for line in refused:
        print(f"pin_quarantine_check: {line}", file=sys.stderr)
    if refused:
        return 1
    print(f"pin_quarantine_check: {len(pins)} pins are old enough")
    return 0


if __name__ == "__main__":
    sys.exit(main())
