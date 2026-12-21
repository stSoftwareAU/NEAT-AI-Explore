# PR Summary — NEAT-AI-core#1059: give the family Deno pin one home

## Summary

Before: Explore kept its own copy of the Deno pin rules. Three tests in
`tests/workflow_setup_deno_consistency_test.ts` checked that every
`denoland/setup-deno` step reads `.deno-version`, that `.deno-version` pins one
2.9.x release, and that each job checks the repository out first. Every family
repository had its own version of these checks, so a Deno upgrade or a rule
change meant editing each one.

After: NEAT-AI-core owns the pin (`.deno-version`, 2.9.9) and the checker
(`scripts/check-deno-pin.sh`). Explore carries byte-for-byte copies of both,
refreshed from core `Develop` on every PR by
`.github/workflows/deno-pin-sync.yml`, which calls core's reusable workflow and
runs the checker. `quality.sh` runs the checker locally. The three duplicated
tests are removed; the setup-deno usage and one-SHA tests stay, because the
checker does not make those checks.

How: copied `scripts/check-deno-pin.sh` (mode 755) from core; `.deno-version`
was already identical. Added the caller workflow, adapted to this repo's
policies (`branches: ["*", "milestone/*"]`, concurrency group on
`github.workflow` and `github.ref`) and listed it in the milestone-branch
`CASES`. `tests/workflow_job_timeout_test.ts` now skips a job that calls a
reusable workflow, because GitHub rejects `timeout-minutes` on such a job;
core's called job sets `timeout-minutes: 10`. CONTRIBUTING and CHANGELOG
updated; `version.json` 0.1.150 → 0.1.151.

Part of stSoftwareAU/NEAT-AI-core#1059.

## Evidence

```mermaid
flowchart LR
    C[NEAT-AI-core Develop<br>.deno-version + check-deno-pin.sh] -->|deno-pin-sync on every PR| E[Explore copies]
    E --> K[scripts/check-deno-pin.sh]
    E --> Q[quality.sh]
```

## Test Plan

- `./scripts/check-deno-pin.sh` → `steps=6`, exit 0.
- `deno test -A tests/workflow_*_test.ts` with the caller workflow present: all
  pass.
- `deno fmt --check`, `deno lint`, `deno check` on the changed files: clean.
- `shellcheck -S warning` and `bash -n` on `scripts/check-deno-pin.sh` and
  `quality.sh`: clean.
