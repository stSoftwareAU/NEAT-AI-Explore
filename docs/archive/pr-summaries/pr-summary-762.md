## Summary

The version bump in `semver-bump.yml`, the only CI job here that pushes commits,
now pushes only with a short-lived GitHub App token for this repository.
NEAT-AI-core's `bot-push` action mints it inside the job. The shared
`ACTIONS_PUSH` token and the `GITHUB_TOKEN` fallback are gone, and the job's own
token is read-only. Without an App secret the push fails the job, and the next
step names the secrets it needs.

Owner step: the two App secrets are not visible to this repository yet. An
organisation admin installs the push App here and stores
`ACTIONS_PUSH_APP_CLIENT_ID` and `ACTIONS_PUSH_APP_PRIVATE_KEY` (README,
"Version-bump credentials"). Until then, `update-version` fails on a pull
request that does not raise `version.json` itself.

Closes #762

## Spec

### Intent and Rationale

- A push made with `GITHUB_TOKEN` starts no workflow run, so the required checks
  would never report on the bumped commit. That leaves an App token.
- `bot-push` already mints one for this repository with `contents: write` only,
  so the caller changes and no shared logic is copied. The token is minted for
  each job and revoked when it ends, so nothing needs renewing by hand.

### Essential Design Decisions

- Only `bot-push` reads the App secrets, on the two lines the base already has.
  No step reads them again, not even to see whether they are set: `bot-push`
  already fails without a token.
- `bot-push`'s error does not say which secrets it needs, so the new
  `Explain a push that failed` step names both without reading them. It cannot
  tell which one is missing. The push runs only when a bump is needed, so a pull
  request that raises its own version passes without the App.
- Dependabot's runs get no Actions secrets. They keep `bot-push`'s own rule: a
  warning, no bump and a passing check. Before this, they fell back to
  `GITHUB_TOKEN`.
- The policy test reads every workflow. It refuses any secret other than the two
  App secrets and `GITHUB_TOKEN`, and any use of `secrets` it cannot name.
- This pull request raises `version.json` itself, because its own
  `update-version` run has no App to push with.

### Undiscoverable Facts

- Intent revalidation: clear — reviewed Develop@8bb1ef588894 — since
  2027-01-01T07:26:31Z (issue opened) — 0 overlapping, 0 cited by an owner, 0
  delivered by this issue. Classification: actionable.
- The organisation secrets this repository can see are `ACTIONS_PUSH`,
  `CODECOV_TOKEN` and `GITLEAKS_LICENSE` (names only were listed). It has no
  repository secrets.
- The push step was skipped in all of the 100 most recent `semver-bump.yml` runs
  since 28 December 2026: each pull request had raised its own version.
- stSoftwareAU/VibeCoder#6566 and stSoftwareAU/VibeCoder#6567 are still open.
  This change follows the contract they describe and uses no code from them.

## Evidence

CI and documentation only, so there is no screenshot.

```mermaid
flowchart LR
    need{Bump needed?} -- no --> pass[Pass]
    need -- yes --> app{App secrets set?}
    app -- yes --> mint[Mint token for this repository] --> push[Push bump] --> checks[Checks run again]
    app -- no --> fail[Fail, naming the secrets needed]
    app -- "no, Dependabot" --> warn[Warn and pass]
```

- Against the old workflow, the policy test reported four faults: it read
  `ACTIONS_PUSH`, gave `bot-push` a shared token, allowed the `GITHUB_TOKEN`
  fallback and granted more than `contents: read`. It reports none now.
- The pinned `bot-push` script was run once by hand with no credential and no
  fallback: exit 1 with "No push credential" for a person, exit 0 with a warning
  for `dependabot[bot]`.
- `actionlint` passes on `semver-bump.yml`.
- `./quality.sh` passes: 222 Python tests, and 79 browser test files with no
  failures. The pinned tools are x86-64 only and this host is arm64, so the gate
  used arm64 builds of the same dprint, Biome and esbuild versions, and the
  container's own Chromium, through the gate's override variables.

Not checked: a live mint and push, which need the App's secrets.

## Test Plan

- New `tests/workflow_push_credentials_test.py`:
  - every workflow is free of shared secrets, and `semver-bump.yml` is the only
    one that uses `bot-push`;
  - 16 fixtures that break the rule each give the exact finding, including a
    secret read by index, in another case, over several lines, in a bare `if`,
    through `toJSON(secrets)` and through `secrets: inherit`;
  - four look-alikes give none;
  - every pull request workflow, including those behind the required checks,
    starts again on a push to the pull request.
- Added to `tests/workflow_semver_bump_test.py`:
  - `test_reads_the_push_app_secrets_only_for_the_core_action` refuses a secret
    read in any other step of the job;
  - `test_names_the_push_app_secrets_when_the_push_fails` checks that the new
    step follows the push, runs only when the push failed, and names both
    secrets;
  - `test_starts_by_itself_on_every_push_to_a_pull_request` pins the automatic
    trigger and the absence of an approval environment.
- No existing assertion was changed or removed.
- Corpus run of the policy test over the 13 workflows: on the base branch it
  reported `semver-bump.yml` only; at the head it reports none.
