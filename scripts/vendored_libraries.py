"""Check the vendored browser libraries and write their SBOM (#735).

`docs/vendor/manifest.json` lists every library file in `docs/vendor/`: which
release it came from, its licence and its SHA-256. These are the only
third-party packages the published site ships.

Usage (from anywhere):
  python3 scripts/vendored_libraries.py check
  python3 scripts/vendored_libraries.py sbom sbom.cdx.json

`check` fails when a file is not listed, a listed file is absent, a checksum
differs, or an entry is incomplete. `sbom` runs the same check first, then
writes a CycloneDX 1.5 SBOM with one component per library.

Exit code: 0 pass, 1 the folder and its manifest disagree, 2 usage error.
"""

import argparse
import collections
import datetime
import hashlib
import json
import sys
import uuid
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
VENDOR_DIR = ROOT / "docs" / "vendor"
MANIFEST = "manifest.json"
FIELDS = (
    "file",
    "name",
    "version",
    "source",
    "sourcePath",
    "licence",
    "releaseDate",
    "sha256",
)


def npm_tarball(name, version):
    """The address npm publishes that release at."""
    base = name.rpartition("/")[2]
    return f"https://registry.npmjs.org/{name}/-/{base}-{version}.tgz"


def release_date(text):
    """The day that YYYY-MM-DD names, or None when it names none."""
    try:
        # strptime alone accepts 2024-2-7, and fromisoformat 20240207.
        date = datetime.datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
    return date if date.strftime("%Y-%m-%d") == text else None


def entry_problems(entry):
    """What is wrong with one manifest entry, whatever the folder holds."""
    if not isinstance(entry, dict):
        return [f"{MANIFEST}: not a library entry: {json.dumps(entry)}"]
    where = entry.get("file") or MANIFEST
    problems = [
        f'{where}: "{field}" must be a non-empty string'
        for field in FIELDS
        if not isinstance(entry.get(field), str) or not entry[field].strip()
    ]
    problems += [
        f'{where}: unknown field "{key}"' for key in entry if key not in FIELDS
    ]
    if problems:
        return problems

    expected = npm_tarball(entry["name"], entry["version"])
    if entry["source"] != expected:
        problems.append(f'{where}: "source" must be {expected}')
    if release_date(entry["releaseDate"]) is None:
        problems.append(
            f'{where}: "releaseDate" must be YYYY-MM-DD, not {entry["releaseDate"]}'
        )
    return problems


def read_libraries(folder):
    """The manifest's entries, and every way it and `folder` disagree."""
    try:
        text = (folder / MANIFEST).read_text(encoding="utf-8")
        manifest = json.loads(text)
    except (OSError, ValueError) as error:
        return [], [f"Cannot read {MANIFEST}: {error}"]
    libraries = manifest.get("libraries") if isinstance(manifest, dict) else None
    if not isinstance(libraries, list):
        return [], [f'{MANIFEST}: "libraries" must be a list']

    problems = [problem for entry in libraries for problem in entry_problems(entry)]
    if problems:
        return libraries, problems

    present = {
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if not path.is_dir()
    } - {MANIFEST}
    listed = collections.Counter(entry["file"] for entry in libraries)
    problems += [f"{file}: listed {n} times" for file, n in listed.items() if n > 1]
    problems += [
        f"{file}: not listed in {MANIFEST}" for file in sorted(present - set(listed))
    ]
    for entry in libraries:
        file = entry["file"]
        if file not in present:
            problems.append(f"{file}: listed in the manifest but absent")
            continue
        actual = hashlib.sha256((folder / file).read_bytes()).hexdigest()
        if actual != entry["sha256"]:
            problems.append(
                f"{file}: SHA-256 is {actual}, but the manifest says {entry['sha256']}"
            )
    return libraries, problems


def component(entry):
    """The CycloneDX component for one manifest entry."""
    purl = f"pkg:npm/{quote(entry['name'])}@{quote(entry['version'])}"
    return {
        "type": "library",
        # The file keeps this unique when one release supplies two files.
        "bom-ref": f"{purl}#{entry['file']}",
        "name": entry["name"],
        "version": entry["version"],
        "hashes": [{"alg": "SHA-256", "content": entry["sha256"]}],
        "licenses": [{"license": {"id": entry["licence"]}}],
        "purl": purl,
        "externalReferences": [{"type": "distribution", "url": entry["source"]}],
    }


def build_sbom(libraries, version):
    """The CycloneDX 1.5 SBOM for this release of the site."""
    now = datetime.datetime.now(datetime.timezone.utc)
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": [{"vendor": "NEAT-AI-Explore", "name": Path(__file__).name}],
            "component": {
                "type": "application",
                "bom-ref": f"neat-ai-explore@{version}",
                "name": "neat-ai-explore",
                "version": version,
            },
        },
        "components": [component(entry) for entry in libraries],
    }


def main(argv):
    """Run the check, then write the SBOM if asked. Returns the exit code."""
    folder = argparse.ArgumentParser(add_help=False)
    folder.add_argument("--vendor-dir", type=Path, default=VENDOR_DIR)
    parser = argparse.ArgumentParser(prog="vendored_libraries.py")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", parents=[folder])
    commands.add_parser("sbom", parents=[folder]).add_argument("output", type=Path)
    options = parser.parse_args(argv)

    libraries, problems = read_libraries(options.vendor_dir)
    if problems:
        for problem in problems:
            print(f"::error::{problem}", file=sys.stderr)
        return 1
    noun = "library" if len(libraries) == 1 else "libraries"
    print(f"{len(libraries)} vendored {noun} match {MANIFEST}")

    if options.command == "sbom":
        text = (ROOT / "version.json").read_text(encoding="utf-8")
        sbom = build_sbom(libraries, json.loads(text)["version"])
        options.output.write_text(json.dumps(sbom, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {options.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
