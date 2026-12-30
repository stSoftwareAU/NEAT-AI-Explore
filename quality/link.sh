#!/usr/bin/env bash
set -euo pipefail

# Checks that the published JavaScript links (#732).
#
# The pinned esbuild bundles every script in `docs/` but the vendored libraries,
# so a missing export, an import of a file that is not there or a syntax error
# fails here and not in a visitor's browser. The bundles go to a throwaway
# directory. Nothing is published from them.
#
# Usage:
#   quality/link.sh [DIRECTORY]
#     DIRECTORY   Holds `docs/`. Defaults to the repository.
#
# LINK_ESBUILD names another esbuild to use, for a host that the pinned one does
# not run on.
#
# Exit status: 0 when every script links, 1 when one does not.

quality="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
esbuild="${LINK_ESBUILD:-}"
[[ -n "$esbuild" ]] || esbuild="$("$quality/install_tool.sh" esbuild)"
cd "${1:-$quality/..}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

scripts=()
while IFS= read -r file; do
  mkdir -p "$work/$(dirname "$file")"
  # A page loads its scripts as `./view.js?v=${v}`, with the build's id, which
  # esbuild takes for a pattern that matches no file. The copy goes without it.
  # shellcheck disable=SC2016  # `${v}` is JavaScript
  sed 's/?v=\${v}`/`/g' "$file" > "$work/$file"
  [[ "$file" == docs/vendor/* ]] || scripts+=("$file")
done < <(find docs -name '*.js' 2> /dev/null | sort)
if [[ ${#scripts[@]} -eq 0 ]]; then
  echo "link: there is no JavaScript in $PWD/docs" >&2
  exit 1
fi

cd "$work"
# esbuild only warns when `module.name` is not exported, and when a pattern
# matches no file. It says nothing of an `await import(…)` that finds no file
# inside a `try`, which is how each page loads its view. All are broken links.
"$esbuild" "${scripts[@]}" --bundle --format=esm --outdir=bundles \
  --metafile=meta.json --log-level=warning --log-limit=0 \
  --log-override:import-is-undefined=error --log-override:empty-glob=error \
  --log-override:ignored-dynamic-import=error
# It leaves an import by address as it is. The site serves its own scripts.
if grep -B2 '"external": true' meta.json | grep '"path"' >&2; then
  echo "link: a script is imported from another site" >&2
  exit 1
fi
echo "link: ${#scripts[@]} scripts link"
