#!/usr/bin/env bash
set -euo pipefail

# Installs a pinned tool and prints the path of its executable (#717).
#
# The pin file names one release of each tool. The download is used only if its
# SHA-256 is the committed one, and is kept in the user's cache directory, so
# the next run starts at once.
#
# Usage:
#   quality/install_tool.sh NAME [PINS]
#     NAME   The tool's key in the pin file, for example `chromium`.
#     PINS   Pin file. Defaults to `quality/tools.json`.
#
# Exit status:
#   0  the tool is installed and its path is on stdout
#   1  unknown tool, another platform, failed download or checksum mismatch

fail() {
  echo "install_tool: $*" >&2
  exit 1
}

[[ $# -ge 1 ]] || fail "usage: install_tool.sh NAME [PINS]"
name="$1"
pins="${2:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/tools.json}"

# Prints one field of the tool's entry.
field() {
  python3 -c '
import json, sys
path, name, key = sys.argv[1:]
with open(path, encoding="utf-8") as pins:
    entry = json.load(pins).get(name)
if entry is None:
    sys.exit(f"install_tool: {name} is not in {path}")
if not entry.get(key):
    sys.exit(f"install_tool: {name} has no {key} in {path}")
print(entry[key])
' "$pins" "$name" "$1"
}

version="$(field version)"
platform="$(field platform)"
url="$(field url)"
sha256="$(field sha256)"
executable="$(field executable)"

host="$(uname -s)-$(uname -m)"
[[ "$host" == "$platform" ]] ||
  fail "$name $version is pinned for $platform and this host is $host"

cache="${XDG_CACHE_HOME:-$HOME/.cache}/neat-ai-explore"
# The checksum is in the name, so a changed pin never finds the old copy.
target="$cache/$name-$version-${sha256:0:12}"

if [[ ! -x "$target/$executable" ]]; then
  mkdir -p "$cache"
  work="$(mktemp -d "$cache/install.XXXXXX")"
  trap 'rm -rf "$work"' EXIT

  echo "install_tool: downloading $name $version" >&2
  curl --fail --silent --show-error --location --retry 3 \
    --proto '=https,file' --proto-redir '=https' \
    --output "$work/archive.zip" "$url" >&2 ||
    fail "could not download $url"

  actual="$(python3 -c '
import hashlib, sys
digest = hashlib.sha256()
with open(sys.argv[1], "rb") as archive:
    for block in iter(lambda: archive.read(1 << 20), b""):
        digest.update(block)
print(digest.hexdigest())
' "$work/archive.zip")"
  [[ "$actual" == "$sha256" ]] ||
    fail "checksum mismatch for $url: expected $sha256, got $actual"

  unzip -q "$work/archive.zip" -d "$work/tool" >&2
  [[ -x "$work/tool/$executable" ]] ||
    fail "$url holds no executable $executable"
  # Another run may have installed the same release meanwhile. Keep that one.
  [[ -e "$target" ]] || mv "$work/tool" "$target"
  [[ -x "$target/$executable" ]] ||
    fail "$target is damaged: delete it and run this again"
fi

echo "$target/$executable"
