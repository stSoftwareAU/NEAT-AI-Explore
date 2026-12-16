# PR Summary — #685: pin Deno 2.9.9 from `.deno-version`

## Summary

Before: the six workflows that install Deno (`deno-quality.yml`,
`dependency-audit.yml`, `dependency-quarantine.yml`, `deploy.yml`,
`semver-bump.yml`, `upgrade-dependencies.yml`) asked `denoland/setup-deno` for
`deno-version: v2.x`, so CI installed whatever the newest Deno 2.x was on the
day it ran.

After: CI installs exactly Deno 2.9.9, read from `.deno-version` at the repo
root, the same file hosts will read. Moving to a new Deno is a one-line change
to that file. This is phase 0 ("freeze") of the Deno migration.

How: added `.deno-version` (`2.9.9`), added a `!.deno-version` exception to
`.gitignore` (it ignores `.*`, so the file would otherwise never be committed),
and replaced `deno-version: v2.x` with `deno-version-file: .deno-version` in
every `denoland/setup-deno` step. The action's SHA pin and its comment are
unchanged. Every one of those jobs already runs `actions/checkout` before
setup-deno (the existing #623 test enforces this), so the file is in the
workspace when the action reads it. `version.json` bumped 0.1.149 → 0.1.150.
There is no issue for this change, so nothing is closed.

## Evidence

```mermaid
flowchart LR
    F[.deno-version 2.9.9] --> CI[setup-deno deno-version-file]
    F --> H[hosts]
```

## Test Plan

Tests first: `tests/workflow_setup_deno_consistency_test.ts` had "every
`denoland/setup-deno` step requests the same Deno version (#623)", which
required `with.deno-version`. It is replaced (updated, not dropped) by:

- "every `denoland/setup-deno` step reads the Deno version from
  `.deno-version`": every setup-deno step sets
  `deno-version-file: .deno-version` and none sets `deno-version`. This keeps
  the #623 no-drift guarantee, now with one source of truth.
- "`.deno-version` pins one exact Deno 2.9.x release": the file holds exactly
  one `2.9.x` version and a newline.

Both failed before the change (6 workflows reported, file missing) and pass
after it. The fixture in `tests/workflow_helpers_test.ts`
(`setupDenoSteps selects only denoland/setup-deno steps`) now uses
`deno-version-file` instead of `deno-version: v2.x`. No test was removed.

With Deno 2.9.9: `deno fmt --check`, `deno lint`,
`deno check helpers/ scripts/ tests/ docs/` clean; `deno test -A --reporter=dot`
gives `ok | 1242 passed (70 steps) | 0 failed`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
