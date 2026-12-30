#!/usr/bin/env bash
set -euo pipefail

# Quality gate for NEAT-AI Explore.
#
# Runs the same checks you want in CI/PR review:
# - Update Deno (best-effort; doesn't fail if Deno is managed by brew/asdf)
# - Format check
# - Lint
# - Links between the published scripts
# - Type check
# - Tests
#
# Last updated: 21-Dec-2025

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Add common Deno installation paths to PATH if deno is not already available
if ! command -v deno &> /dev/null; then
  if [ -x "$HOME/.deno/bin/deno" ]; then
    export PATH="$HOME/.deno/bin:$PATH"
  fi
fi

echo "==> Deno version"
deno --version

echo ""
echo "==> Updating Deno (best-effort)"
if deno upgrade; then
  echo "Deno upgrade: ok"
else
  echo "Deno upgrade: skipped/failed (continuing)"
fi

echo ""
echo "==> Bash syntax (bash -n)"
# Mirror the CI bash-syntax gate locally so a broken script is caught before
# it reaches a PR (#479).
"$ROOT_DIR/quality/bash_syntax.sh"

echo ""
echo "==> ShellCheck"
# Mirror the CI shellcheck gate locally so a linting regression is caught
# before it reaches a PR (#480). Skip gracefully when shellcheck is not
# installed locally — CI enforces it on every PR regardless.
if command -v shellcheck &> /dev/null; then
  "$ROOT_DIR/quality/shellcheck.sh"
else
  echo "shellcheck not installed locally — skipping (CI still enforces it)"
fi

echo ""
echo "==> Deno pin"
# Every setup-deno step must install the one Deno pinned in `.deno-version`.
# The checker is NEAT-AI-core's canonical copy (NEAT-AI-core#1059); it needs
# python3 with PyYAML.
"$ROOT_DIR/scripts/check-deno-pin.sh"

echo ""
echo "==> Format (check)"
# dprint checks everything but TypeScript, which stays with Deno for now (#730).
"$ROOT_DIR/quality/format.sh" --check
deno fmt --check

echo ""
echo "==> Lint"
# Biome lints the JavaScript. TypeScript stays with Deno for now (#731).
"$ROOT_DIR/quality/lint.sh"
deno lint

echo ""
echo "==> Links between scripts"
# A missing export or an unresolved import in the published JavaScript (#732).
"$ROOT_DIR/quality/link.sh"

echo ""
echo "==> Type check"
# The TypeScript that is left. Deno goes with the last of it (#704).
deno check scripts/ tests/*.ts docs/evidence/

echo ""
echo "==> Vendored libraries"
# Every file in docs/vendor/ must match its manifest entry (#735).
python3 "$ROOT_DIR/scripts/vendored_libraries.py" check

echo ""
echo "==> Python tests"
# Tests move from Deno to Python's standard library one group at a time (#704).
"$ROOT_DIR/quality/python_tests.sh"

echo ""
echo "==> Browser tests"
# Plain JavaScript in the Chromium pinned in quality/tools.json (#717).
python3 "$ROOT_DIR/scripts/browser_tests.py"

echo ""
echo "==> Tests"
deno test -A --reporter=dot

echo ""
echo "==> OK"


