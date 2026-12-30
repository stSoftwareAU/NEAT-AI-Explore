#!/usr/bin/env bash
set -euo pipefail

# Python test gate for NEAT-AI Explore (#716).
#
# Runs every `*_test.py` file in a directory with the standard library's
# `unittest`. Finding no tests is a failure: Python before 3.12 exits 0 then,
# and a gate that runs nothing must not pass.
#
# Usage:
#   quality/python_tests.sh [DIR]
#     DIR   Directory with the tests. Defaults to `tests/`.
#
# Exit status:
#   0  every test passed
#   1  a test failed, a test file did not load, or there are no tests

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_DIR="${1:-$ROOT_DIR/tests}"

log="$(mktemp)"
trap 'rm -f "$log"' EXIT

# Write no bytecode into the tree. Keep what a passing test prints to itself.
status=0
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover --buffer \
  --start-directory "$TEST_DIR" --pattern '*_test.py' 2>&1 |
  tee "$log" || status=1

if ! grep -Eq '^Ran [1-9][0-9]* tests? in ' "$log"; then
  echo "python_tests: no tests ran from $TEST_DIR" >&2
  status=1
fi
exit "$status"
