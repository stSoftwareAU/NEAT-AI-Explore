#!/usr/bin/env bash
set -euo pipefail

# Formats every file but TypeScript with the pinned dprint (#730).
#
# The settings are in `dprint.json`. dprint and its plugins are pinned in
# `quality/tools.json`. TypeScript stays with `deno fmt` until it is gone.
#
# Usage:
#   quality/format.sh [--check] [DIRECTORY]
#     --check     Only report the files that are not formatted, and fail.
#     DIRECTORY   Holds `dprint.json` and the files. Defaults to the repository.
#
# FORMAT_DPRINT names another dprint to use, for a host that the pinned one does
# not run on.
#
# Exit status: 0 when every file is formatted, 2 for an unknown option, and
# dprint's own status otherwise.

command=fmt
if [[ "${1:-}" == --check ]]; then
  command=check
  shift
fi
if [[ "${1:-}" == -* ]]; then
  echo "format: unknown option $1" >&2
  exit 2
fi

quality="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
dprint="${FORMAT_DPRINT:-}"
[[ -n "$dprint" ]] || dprint="$("$quality/install_tool.sh" dprint)"
plugins=()
for language in typescript json markdown css html yaml; do
  plugin="$("$quality/install_tool.sh" "dprint-$language")"
  plugins+=("$plugin")
done

cd "${1:-$quality/..}"
status=0
"$dprint" "$command" --config dprint.json --plugins "${plugins[@]}" || status=$?
if [[ $status -ne 0 && "$command" == check ]]; then
  echo "format: run quality/format.sh to format them" >&2
fi
exit "$status"
