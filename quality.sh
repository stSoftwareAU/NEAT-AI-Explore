#!/usr/bin/env bash
set -euo pipefail

# Quality gate for NEAT-AI Explore.
#
# Runs the same checks you want in CI/PR review:
# - Shell scripts
# - Format check
# - Lint
# - Links between the published scripts
# - Vendored libraries
# - Tests
#
# Keep it aligned with `.github/workflows/quality.yml`. The tools are pinned in
# `quality/tools.json`.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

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
echo "==> Format (check)"
"$ROOT_DIR/quality/format.sh" --check

echo ""
echo "==> Lint"
"$ROOT_DIR/quality/lint.sh"

echo ""
echo "==> Links between scripts"
# A missing export or an unresolved import in the published JavaScript (#732).
"$ROOT_DIR/quality/link.sh"

echo ""
echo "==> Vendored libraries"
# Every file in docs/vendor/ must match its manifest entry (#735).
python3 "$ROOT_DIR/scripts/vendored_libraries.py" check

echo ""
echo "==> Python tests"
"$ROOT_DIR/quality/python_tests.sh"

echo ""
echo "==> Browser tests"
# Plain JavaScript in the Chromium pinned in quality/tools.json (#717).
python3 "$ROOT_DIR/scripts/browser_tests.py"

echo ""
echo "==> OK"


