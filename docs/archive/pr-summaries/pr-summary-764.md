## Summary

In `deploy.yml`, only the `deploy` job may now publish to GitHub Pages or
request an OIDC token. The `build` job, which runs the repository's scripts
outside the `production` Environment, has read access only. Closes #764.

| Scope    | Before                                              | After                             |
| -------- | --------------------------------------------------- | --------------------------------- |
| Workflow | `contents: read`, `pages: write`, `id-token: write` | `contents: read`                  |
| `build`  | inherited all three                                 | `contents: read`, `pages: read`   |
| `deploy` | inherited all three                                 | `pages: write`, `id-token: write` |

## Spec

### Intent and Rationale

- A compromised script or action in `build` could have requested an OIDC token
  and used a token with Pages write access, without passing the `production`
  Environment's branch rule.

### Essential Design Decisions

- The workflow level grants only `contents: read`, so a job added later gets no
  write access unless it asks for it.
- `deploy` has no `contents` access: it checks nothing out, and the README of
  the pinned `deploy-pages` lists only `pages: write` and `id-token: write` as
  required.
- `build` keeps `pages: read` because `configure-pages` reads the site's
  settings. Its `enablement` input is off by default and not set here, so it
  writes nothing.
- The rule that a job's `permissions` replace the workflow's was already in
  `tests/workflow_push_credentials_test.py`. It is now `job_permissions` in
  `tests/workflow_helpers.py`, and both workflow tests use it.

### Undiscoverable Facts

- Intent revalidation: clear — reviewed Develop@f19c799bb3d5 — since
  2027-01-01T08:42:31Z (issue opened) — 0 overlapping, 0 cited by an owner, 0
  delivered by this issue. Classification: **actionable**.
- A pull request does not run `deploy.yml`, so the new rights are first used for
  real by the deployment that follows the merge.
- `version.json` is raised here because `update-version` can push the bump only
  when the push App's secrets are set up (#762).

## Evidence

This changes a workflow, its tests and documents, with nothing visual.

- With the tests changed and `deploy.yml` not,
  `test_has_the_permissions_that_pages_needs_and_no_more` failed:
  `{'contents': 'read', 'pages': 'write', 'id-token': 'write'} != {'contents': 'read'}`.
  It passes with the change.
- `actionlint .github/workflows/deploy.yml` reports nothing.
- `./quality.sh` passed: 223 Python tests and 79 browser test files. The host is
  ARM and the pinned tools are x86_64 only, so it ran the ARM builds of the same
  dprint, Biome and esbuild versions, each checked against its published
  checksum, and the host's own Chromium.
- Checked in the source of the pinned actions: `configure-pages` only calls "get
  Pages site", and `deploy-pages` lists artefacts with the runner's own token,
  not `GITHUB_TOKEN`.
- Issue numbers cited: #764 (this issue).

Not checked: a real deployment with the reduced rights. If one were refused, the
site would stay on its previous version and the run would fail.

## Test Plan

- `tests/workflow_deploy_environment_test.py`
  - `test_has_the_permissions_that_pages_needs_and_no_more` (edited): it
    required all three rights at workflow level and in every job, which is what
    the issue asks to remove ("keep only `contents: read` at workflow level").
    It now checks the exact rights of the workflow and of each job, so it fails
    on a write right in `build`, on a missing right in `deploy`, and on any new
    job until that job is listed.
  - `test_reads_the_permissions_a_job_inherits` (new): a job without
    `permissions` gets the workflow's, including `write-all`; its own replace
    them, even when empty; with neither, there are none to report.
- `tests/workflow_push_credentials_test.py`: uses the shared `job_permissions`;
  its cases and expectations are unchanged.
