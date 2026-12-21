## Summary

Bound `jobs.deploy` to the existing `production` Environment so its Develop-only
branch policy governs Pages publishing. Updated deployment guidance and added
structural YAML regression checks. Closes #688.

## Spec

### Intent and Rationale

- The deploy job had no Environment binding, so the existing production branch
  policy did not govern it. Adding the binding applies that policy before the
  job runs.

### Essential Design Decisions

- Preserve the Develop push trigger, path filters, manual dispatch, permissions,
  action pins, timeout, concurrency, build-ID injection, SBOM and Pages steps.
- Authentication remains GitHub Pages with `contents: read`, `pages: write` and
  `id-token: write`. There is no tag trigger or external cloud credential path
  in this workflow. No external trust migration is required.
- Reuse `tests/workflow_helpers.ts::loadWorkflow` and the installed YAML parser;
  accept both scalar and mapping Environment bindings.

### Undiscoverable Facts

- Intent revalidation: clear — reviewed Develop@82f334086b2e — since
  2026-12-21T06:30:08Z (issue opened) — 0 overlapping, 0 cited by an owner, 0
  delivered by this issue. Classification: actionable.
- Read-only GitHub API checks confirmed Develop is the default branch and
  `production` has one custom branch policy, `Develop`, with no reviewer or wait
  timer protection rule.

## Evidence

- #688: Bind deployment jobs to the default-branch-only production Environment.
- The pinned
  [deploy-pages security guidance](https://github.com/actions/deploy-pages/blob/cd2ce8fcbc39b97be8ca5fce6e763baed58fa128/README.md#security-considerations)
  permits a custom Environment name and documents Pages/OIDC authentication.
- Workflow-only change; validation uses parsed workflow configuration rather
  than browser screenshots.

```mermaid
flowchart LR
    push["Develop push matching path filters"] --> policy
    manual["Manual dispatch on Develop"] --> policy
    policy["production Environment: Develop branch policy"] --> deploy
    deploy["Deploy job: build ID, SBOM, GitHub Pages"]
```

## Test Plan

- [x] Added `tests/workflow_deploy_environment_test.ts`. The binding test failed
      against the unmodified base workflow with
      `deploy.yml jobs.deploy must bind
      to the production Environment`,
      then passed after the binding was added.
- [x] Three accepted YAML fixtures cover scalar, mapping and wrapped forms. Ten
      rejected fixtures cover absent, wrong, malformed or misplaced bindings,
      including a commented binding and a look-alike inside a multiline `run`.
      Each rejected fixture passes when its job binding is repaired.
- [x] The Develop trigger/path-filter and authentication-permission tests pin
      existing behaviour and passed on base and head. No existing tests or
      assertions were removed. No second copy of the Environment policy was
      found.
- Scoped workflow corpus: `.github/workflows/deploy.yml` on base produced the
  expected missing-binding finding; head passed. False positives: 0; false
  negatives: 0. Markdown archives and other workflows are outside this check.
- `deno test --allow-read tests/workflow_deploy_environment_test.ts
  tests/workflow_helpers_test.ts`:
  passed, 15 tests.
- `deno lint tests/workflow_deploy_environment_test.ts` and
  `deno check tests/workflow_deploy_environment_test.ts`: passed.
- `actionlint .github/workflows/deploy.yml`: passed.
- `./quality.sh < /dev/null`: passed, including formatting, lint,
  repository-wide type checking, Bash syntax, ShellCheck and 1,247 tests (70
  steps), zero failures. Its best-effort Deno upgrade was skipped because
  `/usr/local/bin/deno` is owned by root; the gate ran with Deno 2.9.9.

## Deno regression avoided

Used existing Deno/YAML tooling without adding Node tooling or dependencies.

## Merge verification

CI and the normal worker review are pending.

Not performed: publishing or live post-deployment observations, which are
outside this issue's acceptance scope. Remaining implementation risks: none
identified.
