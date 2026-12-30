#!/usr/bin/env bash
set -euo pipefail

# Lints the JavaScript with the pinned Biome (#731).
#
# The rules and the files are in `biome.json`. A warning fails as an error does.
# Biome is pinned in `quality/tools.json`. TypeScript stays with `deno lint`
# until it is gone.
#
# Usage:
#   quality/lint.sh [DIRECTORY] [OPTION ...]
#     DIRECTORY   Holds `biome.json` and the files. Defaults to the repository.
#     OPTION      Passed on to `biome lint`, for example `--write`.
#
# LINT_BIOME names another Biome to use, for a host that the pinned one does not
# run on.
#
# Exit status: 0 when there is no finding, 1 when there is one.

quality="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
directory="$quality/.."
if [[ $# -gt 0 && "$1" != -* ]]; then
  directory="$1"
  shift
fi
biome="${LINT_BIOME:-}"
[[ -n "$biome" ]] || biome="$("$quality/install_tool.sh" biome)"

cd "$directory"
exec "$biome" lint --error-on-warnings --max-diagnostics=none "$@"
