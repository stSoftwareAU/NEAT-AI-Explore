#!/usr/bin/env bash
set -euo pipefail

# Installs a pinned tool and prints the path of the file to use (#717).
#
# The pin file names one release of each tool. The download is used only if its
# SHA-256 is the committed one, and is kept in the user's cache directory, so
# the next run starts at once. A `.zip` or `.tgz` download is unpacked. Any other
# download is the tool's one file (#730).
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

fields="$(python3 -c '
import json, sys
path, name, *keys = sys.argv[1:]
with open(path, encoding="utf-8") as pins:
    entry = json.load(pins).get(name)
if entry is None:
    sys.exit(f"install_tool: {name} is not in {path}")
for key in keys:
    if not entry.get(key):
        sys.exit(f"install_tool: {name} has no {key} in {path}")
    print(entry[key])
' "$pins" "$name" version platform url sha256 file)"
{
  read -r version
  read -r platform
  read -r url
  read -r sha256
  read -r file
} <<< "$fields"

host="$(uname -s)-$(uname -m)"
[[ "$platform" == any || "$host" == "$platform" ]] ||
  fail "$name $version is pinned for $platform and this host is $host"

cache="${XDG_CACHE_HOME:-$HOME/.cache}/neat-ai-explore"
# The checksum is in the name, so a changed pin never finds the old copy.
target="$cache/$name-$version-${sha256:0:12}"

if [[ ! -x "$target/$file" ]]; then
  mkdir -p "$cache"
  work="$(mktemp -d "$cache/install.XXXXXX")"
  trap 'rm -rf "$work"' EXIT

  echo "install_tool: downloading $name $version" >&2
  curl --fail --silent --show-error --location --retry 3 \
    --proto '=https,file' --proto-redir '=https' \
    --output "$work/download" "$url" >&2 ||
    fail "could not download $url"

  actual="$(python3 -c '
import hashlib, sys
digest = hashlib.sha256()
with open(sys.argv[1], "rb") as archive:
    for block in iter(lambda: archive.read(1 << 20), b""):
        digest.update(block)
print(digest.hexdigest())
' "$work/download")"
  [[ "$actual" == "$sha256" ]] ||
    fail "checksum mismatch for $url: expected $sha256, got $actual"

  if [[ "$url" == *.zip ]]; then
    unzip -q "$work/download" -d "$work/tool" >&2
  elif [[ "$url" == *.tgz ]]; then
    mkdir "$work/tool"
    tar -xzf "$work/download" -C "$work/tool" --no-same-owner >&2
  else
    mkdir "$work/tool"
    chmod +x "$work/download"
    mv "$work/download" "$work/tool/$file"
  fi
  [[ -x "$work/tool/$file" ]] ||
    fail "$url holds no $file"
  # Another run may have installed the same release meanwhile. Keep that one.
  [[ -e "$target" ]] || mv "$work/tool" "$target"
  [[ -x "$target/$file" ]] ||
    fail "$target is damaged: delete it and run this again"
fi

echo "$target/$file"
