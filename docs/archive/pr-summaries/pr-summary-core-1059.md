# PR Summary — NEAT-AI-core#1059: give the family Deno pin one home

## Summary

Before: Explore kept its own copy of the Deno pin rules. Three tests in
`tests/workflow_setup_deno_consistency_test.ts` checked that every
`denoland/setup-deno` step reads `.deno-version`, that `.deno-version` pins one
2.9.x release, and that each job checks the repository out first. Every family
repository had its own version of these checks, so a Deno upgrade or a rule
change meant editing each one.

After: NEAT-AI-core owns the pin (`.deno-version`, 2.9.9) and the checker
(`scripts/check-deno-pin.sh`). Explore carries byte-for-byte copies of both.
`tests/deno_pin_check_test.ts` runs the checker in the Quality Gate, and
`quality.sh` runs it locally. The three duplicated tests are removed; the
setup-deno usage and one-SHA tests stay, because the checker does not make those
checks. Refreshing the copies from core on every PR needs core's reusable
`deno-pin-sync.yml`, which is not in core yet, so that caller workflow is a
follow-up.

How: copied `scripts/check-deno-pin.sh` (mode 755) from core; `.deno-version`
was already identical. Added `tests/deno_pin_check_test.ts`, which runs the
checker against the repository and fails on any violation or on a vacuous sweep.
CONTRIBUTING and CHANGELOG updated.

Part of stSoftwareAU/NEAT-AI-core#1059.

## Evidence

```mermaid
flowchart LR
    C[NEAT-AI-core Develop<br>.deno-version + check-deno-pin.sh] -->|byte-for-byte copy| E[Explore copies]
    E --> T[tests/deno_pin_check_test.ts<br>Quality Gate]
    E --> Q[quality.sh]
```

## Test Plan

- `./scripts/check-deno-pin.sh` → `steps=6`, exit 0.
- `deno test -A tests/deno_pin_check_test.ts tests/workflow_*_test.ts`: 105
  passed. With `.deno-version` set to `v2.x`, the new test fails with exit 1.
- `deno fmt --check`, `deno lint`, `deno check` on the changed files: clean.
- `shellcheck -S warning` and `bash -n` on `scripts/check-deno-pin.sh` and
  `quality.sh`: clean.
