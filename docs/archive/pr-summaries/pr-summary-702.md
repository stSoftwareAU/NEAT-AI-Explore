## Summary

The local server, the build-ID injection and the version guard are now
standard-library Python: `helpers/server.py`, `scripts/inject_build_id.py` and
`scripts/check_version_no_downgrade.py`. The three TypeScript files are deleted.
`deploy.yml` and `semver-bump.yml` run the scripts, and `a11y.yml` serves
`docs/` with the new server instead of npm's `http-server`.
`jsr_quarantine_check.ts` and `generate_sbom.ts` are untouched, so `deploy.yml`
still installs Deno for the SBOM.

Closes #702

## Spec

### Intent and Rationale

- Step 2 of #700: these jobs are too small for a Rust build, and `python3` is
  already on the runners.
- The tests stay in TypeScript and drive the Python, so the old assertions judge
  the port. Moving the tests is #704, still open.

### Essential Design Decisions

- The injector works on bytes. Text mode would rewrite line endings.
- The server has a literal content-type table, because Python's `mimetypes`
  reads the host's files and would differ between machines.
- `semver-bump.yml` no longer installs Deno. Its three inline `deno eval` calls
  became Python too, since they were the only other use of it.
- `docs/sw.js` changes in one comment, which named the deleted script.
  "Byte-identical" is therefore judged on the script's output for the same
  source.
- Assumption: "refuses paths outside `docs`" includes symlinks. The Deno server
  followed a symlink out of the folder; this one returns 404.

### Undiscoverable Facts

- Intent revalidation: unverified — reviewed Develop@0b933066d7c1 — since
  2026-12-27T02:33:30Z (issue opened). Checked by hand with `gh api` for each
  named file: only #706 touched one (`a11y.yml`, an exact Node pin), and it is
  kept. Classification: **actionable**.
- The Deno server also answered `Range` requests, sent `ETag` and
  `Last-Modified`, and gave 405 for `POST`. The Python one ignores `Range`,
  sends neither header and gives 501. Nothing in `docs/` relies on these.
- A path with a malformed escape (`/%zz`, `/%ff`, `/%`) or an encoded NUL made
  the Deno server answer 500. The Python one treats it as any missing path: 404,
  or the entry page for a browser navigation.
- `/..%2fdeno.json` used to redirect to `/deno.json`, which was then missing. It
  is now treated as missing directly.
- Redirects now send a relative `Location` (`/graph/`), not an absolute URL, and
  `//graph` reaches `/graph/` in one redirect instead of two.
- CI's `semver-bump.yml` raises the version on this PR, using the new scripts.

## Evidence

No visual change. Old and new were compared on the base commit's `docs/`:

| Comparison                                       | Result                          |
| ------------------------------------------------ | ------------------------------- |
| Every file through both servers                  | 438 files, 0 differences        |
| `diff -r` of both injectors' output              | identical                       |
| 21 paths, `GET` and `HEAD`, HTML accepted or not | 16 same, 5 differ (below)       |
| Explorer and Graph pages in headless Chromium    | no errors from the local server |
| `semgrep --config p/default` on changed code     | 0 findings                      |
| `./quality.sh`                                   | passed, 1260 tests, 0 failures  |

"Difference" means status, content type or body. The 21 paths cover missing,
dot-prefixed, traversal, malformed, directory and redirecting paths. The five
that differ are `/..%2fdeno.json`, `/index.html%00`, `/%zz`, `/%ff` and `/%`, as
described above. A plain 404 is the same as before: `text/plain;charset=UTF-8`
with the body `Not Found`.

```mermaid
flowchart LR
    deploy[deploy.yml] --> inject[inject_build_id.py] --> upload[Pages upload] --> pages[deploy job]
    inject -. non-zero exit .-> stop[stops before publishing]
    bump[semver-bump.yml] --> guard[check_version_no_downgrade.py]
    a11y[a11y.yml] --> server[server.py]
    local[server.sh] --> server
```

## Acceptance Criteria

<!-- vibe-spec-review inputs="diff+issue-body" -->

- **met** — The existing tests for each script pass against the Python. —
  evidence: `tests/version_no_downgrade_test.ts`, `tests/pwa_test.ts`,
  `tests/entry_page_pwa_wiring_test.ts`; the server had no tests, so
  `tests/server_test.ts` is new — reviewer: met
- **met** — The published files are byte-identical apart from the build id. —
  evidence:
  `tests/entry_page_pwa_wiring_test.ts::injection changes nothing but the placeholder`,
  and the `diff -r` above — reviewer: partial — reason: the reviewer accepts the
  script's output, and marked partial only because this PR also corrects one
  comment in `docs/sw.js` that named the deleted script
- **met** — The server gives the same types and refuses paths outside `docs`, as
  now. — evidence:
  `tests/server_test.ts::server sends the right type and bytes for every docs/ type`,
  `tests/server_test.ts::server refuses paths outside the served directory` —
  reviewer: met
- **unrequested** — `semver-bump.yml` loses its Deno setup and inline
  `deno eval` calls — reviewer: unrequested — reason: with the guard ported they
  were its only reason to install Deno
- **unrequested** — the base version file moves from `/tmp` to `$RUNNER_TEMP` —
  reviewer: unrequested — reason: lets the new test run the real step without a
  shared path
- **unrequested** — symlinks leading out of the served folder are refused —
  reviewer: unrequested — reason: part of refusing paths outside `docs`
- **unrequested** — dot-prefixed paths give 404 — reviewer: unrequested —
  reason: not new; the Deno server did this, and the comparison above confirms
  it
- **unrequested** — git's own error reaches the log when the base version cannot
  be read — reviewer: unrequested — reason: the old script discarded the cause
  of the failure
- **unrequested** — `CONTRIBUTING.md` points to `./helpers/server.sh` for local
  development — reviewer: unrequested — reason: it is the server this issue
  replaces

## Standards Review

<!-- vibe-standards-review inputs="diff+CODING-STANDARDS.md" -->

- **violation** — the new scripts broke an existing test that banned Python
  under `scripts/` — evidence: `tests/deno_lock_playwright_test.ts:88` — reason:
  fixed in this diff
- **violation** — the scanner image's list of tools the tests need omitted
  `curl` — evidence: `.oss-scanner/Dockerfile:8` — reason: fixed in this diff
- **violation** — the check for third-party Python imports asserted only success
  (a dummy test) — evidence: `tests/deno_lock_playwright_test.ts:113` — reason:
  fixed in this diff; found by the pre-PR verifier, and the test now compares
  the import result reported for each script
- **clean** — path confinement, fail-loud exits, workflow invariants, secrets,
  superseded code, documentation, Australian English, and the other
  review-enforced test rules ("how", source-grep and refusal tests)

## Test Plan

All passed in the final `./quality.sh` run.

New:

- `tests/server_test.ts`: types, containment (`..`, encoded, backslash, NUL,
  symlink), hidden files, no listings, entry-page fallback, the plain-text 404,
  redirects, `HEAD`, a taken port, `SERVE_DIR`. The 404 test failed against the
  first `server.py`, which sent an HTML error page; the other 8 failed before
  `server.py` existed.
- `tests/workflow_semver_bump_test.ts`: runs the real check, bump and guard
  steps in throwaway repositories.
- `tests/entry_page_pwa_wiring_test.ts`: byte preservation, and the real
  `deploy.yml` step failing on a missing placeholder.
- `tests/workflow_a11y_paths_filter_test.ts`: runs the real serve step, both
  succeeding and failing with the server's log.
- `tests/version_no_downgrade_test.ts`: an empty `--base-ref` is refused, and
  git's cause is shown.

Changed expectations:

- `tests/deno_lock_playwright_test.ts`: "no Python files remain under scripts/"
  is untrue because the issue asks to replace the scripts "with Python scripts
  that use only the standard library". It now checks exactly that, by comparing
  the import result for each script, with a `playwright` import as the refused
  case, so the Playwright protection stays.
- `tests/workflow_a11y_npm_install_retry_test.ts` and
  `tests/workflow_npm_install_pinning_test.ts`: `http-server` is no longer
  installed. The `pa11y-ci` pin and retry checks remain.
- `tests/workflow_a11y_paths_filter_test.ts`: the deleted `helpers/server.ts`
  becomes `helpers/server.sh` in the skip list; `helpers/server.py` now scans.
- `tests/workflow_deno_cache_test.ts`: at least 5 `setup-deno` steps, not 6.
- `tests/workflow_deploy_environment_test.ts`: the trigger path is the `.py`.
- `tests/version_no_downgrade_test.ts`: the invalid-token test also checks the
  message, so a missing `python3` cannot satisfy it.

Not checked:

- The changed workflows have not run on GitHub yet; `pa11y-ci` was not run here.
- Python 3.9 was checked for syntax only. Tests ran on 3.13.
- The scanner image was not built.
- The headless Chromium check ran before the 404 body changed to plain text and
  was not repeated.
- CodeQL scans only JavaScript/TypeScript and Actions, so it no longer covers
  these three scripts. Semgrep does.
