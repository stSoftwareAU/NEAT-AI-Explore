# Changelog

All notable changes to **NEAT-AI Explore** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The source of truth for the current version string is
[`version.json`](version.json). The `.github/workflows/semver-bump.yml` action
auto-increments the patch component on PRs that don't change `version.json`
themselves; minor and major bumps are made manually when warranted.

> **🇦🇺 Spelling:** Australian English (`colour`, `behaviour`, ...) throughout.

---

## [Unreleased]

### Security

- **Only the deploy job can publish the site (#764).** `deploy.yml` gave its
  `build` job `pages: write` and `id-token: write` too, though that job runs the
  repository's scripts outside the `production` Environment. It now has read
  access only.
- **The version bump is pushed only with a short-lived token for this repository
  (#762).** `semver-bump.yml` mints a GitHub App token in the job, with
  `contents: write` only; the shared `ACTIONS_PUSH` token and the `GITHUB_TOKEN`
  fallback are gone. Without the App a PR that needs a bump fails (Dependabot's
  only warns), so raise the patch in the PR.
- **The secret scan is now NEAT-AI-core's shared one (NEAT-AI-core#1116).**
  `gitleaks.yml` calls core's action, so the whole family runs one pinned
  gitleaks version (now 8.30.1) and Dependabot moves it. Every pull request gets
  the same free scan, with no licence. `quality/gitleaks_scan.sh` is gone.
- **The Semgrep scan is now NEAT-AI-core's shared one (NEAT-AI-core#1106).**
  `semgrep.yml` calls core's action, so the whole family runs one pinned Semgrep
  version (now 1.175.0) and Dependabot moves it. A Docker Hub outage no longer
  fails the check: the same version is installed from PyPI.
- **CodeQL scans PRs into milestone branches (NEAT-AI-Discovery#2651).**
  `codeql.yml` ran only on PRs into `Develop`, so a milestone's sub-issue PRs
  were first scanned at the rollup. Its filter now includes `milestone/*`.
- **The accessibility check runs an exact, patched Node (#690).** `a11y.yml`
  asked for `lts/*`, which once resolved to a release with a known critical
  flaw. It now pins 26.15.1 and fails before installing anything if the runner
  serves another version.
- **A crashed Semgrep scan now fails its check (NEAT-AI#4425).** `semgrep ci`
  exits 0 by default when Semgrep itself fails, so the check could pass without
  a completed scan. `semgrep.yml` now passes `--no-suppress-errors`.
- **CI fixes from the family's security scan (NEAT-AI-Backpropagation#251 and
  #258).** `deno-pin-sync.yml` pins NEAT-AI-core's reusable workflow to a commit
  SHA, because it receives this repository's push credentials, and the SHA
  pinning test now covers reusable workflows. The Semgrep job no longer receives
  a token that would have stopped its scan.

### Changed

- **The documents no longer send anyone to Deno (#738).** The README, the
  contributing guide, the security policy and the scanner's threat model
  describe the Python and browser tests, the pinned tools, and how to bump a pin
  in an emergency. The sibling-repository table says what NEAT-AI and Discovery
  are now. A test keeps the word out of everything but the project's history.
- **Deno is gone (#737).** Its configuration, lockfile, version pin, scripts,
  workflows and last tests are deleted. `quality.sh` and the `Quality Gate`
  check run on Python, Bash and the tools pinned in `quality/tools.json`. The
  coverage upload went with the Deno tests. The OSS Scanner image installs the
  same pinned tools and no longer builds on Deno's image.
- **A pinned tool or browser library must be a day old (#736).** The required
  `dependency-quarantine` check now also reads `quality/tools.json` and
  `docs/vendor/manifest.json`. It fails on a release younger than
  `VIBE_BUMP_QUARANTINE_HOURS`, and on a pin without a version, a checksum or a
  release date.
- **The screenshots are taken by a Python script (#734).**
  `scripts/capture_screenshots.py` replaces `scripts/generate_pwa_assets.ts`. It
  drives the pinned Chromium with the standard library only, without Playwright.
  It also opens the app's overview first, so the pictures of the open modal can
  be taken again. The tests of the icons moved to Python with it.
- **Broken links between the published scripts are caught (#732).**
  `quality/link.sh` bundles the JavaScript with an esbuild pinned in
  `quality/tools.json`, and fails on a missing export, an import of a file that
  is not there, a page whose view is not there, an import from another site and
  a syntax error. The bundles are thrown away. `deno check` now covers only the
  TypeScript that is left.
- **Biome lints the JavaScript (#731).** `quality/lint.sh` replaces `deno lint`
  for every JavaScript file it covered, and a warning now fails too. Biome is
  pinned in `quality/tools.json` and its settings are in `biome.json`. Each
  finding is fixed; no rule is switched off. `deno lint` keeps the TypeScript.
- **dprint checks the formatting of everything but TypeScript (#730).**
  `quality/format.sh` formats JavaScript, JSON, Markdown, CSS, HTML and YAML,
  and its `--check` step replaces most of `deno fmt --check`. dprint and its
  plugins are pinned in `quality/tools.json`. The files are reformatted once:
  layout only.
- **The entry page and service worker tests run in a real browser (#720).** The
  8 files are plain JavaScript under `tests/browser/` now, no longer TypeScript
  in Deno. The cases that list folders or run the build ID script are in
  `tests/entry_page_pwa_wiring_test.py`. A new entry page also goes in
  `tests/browser/entry_pages.json`, and a test says so when it is forgotten.
- **The theme, trace page and module loading tests run in a real browser
  (#726).** The 9 files (57 cases) are plain JavaScript under `tests/browser/`
  now, no longer TypeScript in Deno. A new helper, `frame_helpers.js`, gives a
  test a page of its own. The test that the entry modules load now also fails
  when a file they import is missing.
- **The widget tests run in a real browser (#725).** The tests of the front
  page's widgets (10 files, 101 cases) are plain JavaScript under
- **The diagnostics tests run in a real browser (#724).** The tests of the
  diagnostics and observation panels (11 files, 219 cases) are plain JavaScript
- **The model tests run in a real browser (#723).** The tests of the snapshot
  loader, the model and its analysis (15 files, 155 cases) are plain JavaScript
  under `tests/browser/` now, no longer TypeScript in Deno. No case was dropped.
- **The compare tests run in a real browser (#722).** The tests of the compare
  page (2 files, 11 cases) are plain JavaScript under `tests/browser/` now, no
- **The subgraph tests run in a real browser (#721).** The tests of the subgraph
  view and its cache (2 files, 40 cases) are plain JavaScript under
- **The sankey tests run in a real browser (#719).** The tests of the Sankey
  view (9 files, 108 cases) are plain JavaScript under `tests/browser/` now, no
  longer TypeScript in Deno. No case was dropped.
- **The graph tests run in a real browser (#718).** The tests of the graph view
  and its modules (10 files, 147 cases) are plain JavaScript under
  `tests/browser/` now, no longer TypeScript in Deno. No case was dropped.
- **The SBOM lists the libraries the site ships (#735).** It was built from
  `deno.lock`, which holds only development tools, and left out the one vendored
  library. `docs/vendor/manifest.json` now lists each library with its version,
  source, licence, release date and SHA-256; `scripts/vendored_libraries.py`
  checks the folder against it on every pull request and writes the SBOM from it
  in `deploy.yml`, which no longer installs Deno. `fflate.browser.js` is byte
  for byte fflate 0.8.2.
- **The graph tests run in a real browser (#718).** The tests of the graph view
  and its modules (10 files, 147 cases) are plain JavaScript under
  `tests/browser/` now, no longer TypeScript in Deno. No case was dropped.
- **The sankey tests run in a real browser (#719).** The tests of the Sankey
  view (9 files, 108 cases) are plain JavaScript under `tests/browser/` now, no
  longer TypeScript in Deno. No case was dropped.
- **The subgraph tests run in a real browser (#721).** The tests of the subgraph
  view and its cache (2 files, 40 cases) are plain JavaScript under
  `tests/browser/` now, no longer TypeScript in Deno. No case was dropped.
- **The compare tests run in a real browser (#722).** The tests of the compare
  page (2 files, 11 cases) are plain JavaScript under `tests/browser/` now, no
  longer TypeScript in Deno. No case was dropped.
- **The model tests run in a real browser (#723).** The tests of the snapshot
  loader, the model and its analysis (15 files, 155 cases) are plain JavaScript
- **The diagnostics tests run in a real browser (#724).** The tests of the
  diagnostics and observation panels (11 files, 219 cases) are plain JavaScript
  under `tests/browser/` now, no longer TypeScript in Deno. No case was dropped.
- **The widget tests run in a real browser (#725).** The tests of the front
  page's widgets (10 files, 101 cases) are plain JavaScript under
  `tests/browser/` now, no longer TypeScript in Deno. No case was dropped.
- **The theme, trace page and module loading tests run in a real browser
  (#726).** The 9 files (57 cases) are plain JavaScript under `tests/browser/`
  now, no longer TypeScript in Deno. A new helper, `frame_helpers.js`, gives a
  test a page of its own. The test that the entry modules load now also fails
  when a file they import is missing.
- **The quality gate runs Python tests (#716).** `quality/python_tests.sh` runs
  every `tests/*_test.py` with the standard library's `unittest`, locally and in
  the `Quality Gate` job, and fails when it finds no tests. The tests of the
  local server and the version guard are the first to move there from Deno.
- **The tests of the shell gates and of the repository's documents are in Python
  (#729).** So is the check that the Python scripts import only the standard
  library.
- **The tests of the workflows' triggers, gates and runtimes are in Python
  (#727).** They read the workflows with PyYAML, which GitHub's runners carry. A
  key given twice in a workflow is now an error, as it is on GitHub.
- **The tests of the workflows' pins, credentials and scripts are in Python
  (#728).** Only the workflow tests that describe Deno itself are left in
  TypeScript. The credential test now covers every checkout, not a list of them,
  and the `pa11y-ci` install step is run against a failing `npm` rather than
  read.
- **The tests of the shell gates and of the repository's documents are in Python
  (#729).** So is the check that the Python scripts import only the standard
  library.
- **A version bump that cannot be pushed now fails its check
  (NEAT-AI-core#1105).** `semver-bump.yml` pushed with `git push || echo`, so a
  refused push passed. It now uses the family's shared `bot-push` action from
  NEAT-AI-core, pinned to a commit, and keeps no credential in the checkout.
- **Python serves and publishes the site (#702).** The local server, the
  build-ID injection and the version guard are now standard-library Python
  (`helpers/server.py`, `scripts/inject_build_id.py`,
  `scripts/check_version_no_downgrade.py`); `deploy.yml` and `semver-bump.yml`
  run the scripts, and `a11y.yml` serves `docs/` with the same server instead of
  npm's `http-server`. `semver-bump.yml` no longer installs Deno. The server
  sends the same content types and now also refuses a symlink that leads out of
  the served folder.
- **Python draws the icons and the favicon (#733).** `scripts/render_icons.py`
  replaces the icon half of `scripts/generate_pwa_assets.ts` and all of
  `scripts/raster.ts`, with the standard library only. It draws the same pixels:
  the tests compare every icon with a checksum taken from the TypeScript.
- **Pages deploys from its own job.** `.github/workflows/deploy.yml` built,
  uploaded and deployed the site in one job, and the deploy step sometimes ran
  before GitHub listed the artefact, failing the run (16 and 23 December).
  Re-running it uploaded a second artefact, which the deploy also refuses. The
  `build` job now uploads and the `deploy` job deploys, so a failed deploy can
  be re-run on its own.

- **The quarantine gate exempts our own `@stsoftware` scope
  (NEAT-AI-Backpropagation#261).** `scripts/jsr_quarantine_check.ts` exempted
  only `@stsoftwareau`, but `@stsoftware/neat-ai` and `@stsoftware/tags` are
  published under `@stsoftware`, so a new release of either would have failed
  the gate for a day.

- **Dependabot moves the Markdown lint pin to each core release
  (NEAT-AI-core#1081).** The new `.github/dependabot.yml` runs the
  `github-actions` updater weekly, allowed only NEAT-AI-core, with no cooldown
  for `stSoftwareAU` modules (NEAT-AI-Backpropagation#261). The pin's trailing
  comment now names the core release the SHA is (`v0.47.15`), so Dependabot
  rewrites the SHA and the comment together instead of someone editing them by
  hand.

- **Markdown lint runs NEAT-AI-core's shared action (NEAT-AI-core#1079).** The
  `markdownlint` job in `.github/workflows/markdown-lint.yml` now calls
  `stSoftwareAU/NEAT-AI-core/.github/actions/markdown-lint`, pinned to a core
  commit SHA like every other action, which checks out without persisted
  credentials, sets up an exact patched Node and runs the family's pinned
  markdownlint-cli2 against this repository's own `.markdownlint-cli2.jsonc`.
  Moving the lint forward means moving that SHA. The persist-credentials test
  now checks that the job leaves its checkout to core's SHA-pinned action.

- **The Deno pin is refreshed from NEAT-AI-core on every PR
  (NEAT-AI-core#1059).** `.github/workflows/deno-pin-sync.yml` calls core's
  reusable Deno pin sync workflow, which copies `.deno-version` and
  `scripts/check-deno-pin.sh` from core `Develop`, commits any change onto the
  PR branch and runs the checker. The job-timeout test now skips jobs that call
  a reusable workflow, since GitHub doesn't allow `timeout-minutes` there;
  core's job sets its own.

- The Deno pin has one home, NEAT-AI-core (NEAT-AI-core#1059).
  `scripts/check-deno-pin.sh` is a byte-for-byte copy of core's canonical
  checker and `.deno-version` of core's pin, so a Deno upgrade or a rule change
  is one change in core. The checker runs in CI through
  `tests/deno_pin_check_test.ts` and locally through `quality.sh`. The three pin
  tests in `tests/workflow_setup_deno_consistency_test.ts` (reads
  `.deno-version`, pins one 2.9.x release, checkout before setup-deno) are
  removed because the checker enforces each of them; the setup-deno usage and
  one-SHA tests stay. Refreshing the copies from core on every PR is a follow-up
  that needs core's reusable `deno-pin-sync.yml` workflow first.

### Removed

- Retired the unused `scripts/capture_*`, `scripts/verify_*` and
  `scripts/benchmark_*` harnesses and their exclusive server helper and tests
  (#701). Generated evidence and workflow-run scripts are retained. Playwright
  and Astral remain dependencies of surviving asset and evidence scripts.

- The `Ruleset Drift` check (`ruleset-drift.yml`, `deno task rulesets:check`)
  and the `.github/rulesets/*.json` copies of the live rulesets. The rulesets
  change often as CI checks improve, so the check kept going red and its only
  fix was to copy live back into the repo (#678). The live rulesets are now the
  only source of truth. The tests that read the copies are gone; the `paths:`
  gotcha they guarded is kept by
  `tests/workflow_pull_request_paths_filter_test.ts`, which forbids a `paths:`
  or `paths-ignore:` filter on any workflow's `pull_request` trigger.

### Fixed

- The README claimed `dependency-quarantine` was not yet a required check on
  `Develop` and its required-checks table omitted it; both rulesets require it,
  the README now says so, and `tests/ruleset_required_checks_test.ts` fails when
  the table and the ruleset mirrors disagree (#674).
- `.github/rulesets/develop.json` had drifted from the live `Develop` ruleset:
  it listed `quality` and `dependency-quarantine` while live requires
  `update-version`, `a11y`, `gitleaks`, `markdownlint`, `dependency-review`,
  `semgrep`, `shellcheck` and `Quality Gate`. Both mirrors are now exported from
  live (new `milestone.json`), and `ruleset-drift.yml` /
  `deno task rulesets:check` fails on any future drift. A test also requires
  every required context to be an unfiltered `pull_request` job (#658).
- The `actions/checkout` + `denoland/setup-deno` preamble, copy-pasted across
  six workflows, can no longer drift apart unnoticed (#623). The pair itself
  cannot be extracted: a local composite action is read from the workspace, so
  the runner resolves it only _after_ `actions/checkout` has run, and a reusable
  workflow runs as its own job rather than preparing the calling job's steps.
  What was actually at risk — one copy left on an older `denoland/setup-deno`
  pin or a different `deno-version` after a partial bump — is now a CI failure:
  `tests/workflow_setup_deno_consistency_test.ts` fails when the six copies
  disagree on the pinned SHA or the requested Deno version, or when a job
  installs Deno without checking the repository out first. This mirrors the
  existing single-SHA gate on `actions/checkout` (#293).

- The a11y gate no longer installs whatever npm serves at run time (#617).
  `.github/workflows/a11y.yml` ran `npm install -g pa11y-ci http-server` with no
  version pin, so a hijacked or maliciously republished release of either tool —
  or of `pa11y-ci`'s large transitive tree, `puppeteer-core` included — executed
  on the runner the moment it was published. A `run:` block is not a manifest,
  so neither `deno.json`'s `minimumDependencyAge` nor
  `scripts/jsr_quarantine_check.ts` ever covered it. Both are pinned
  (`pa11y-ci@4.1.1`, `http-server@14.1.1`), matching the `markdownlint-cli2` pin
  from #610, and a new repo-wide test fails any workflow that installs an
  unpinned npm package.
- The actionlint install script is fetched from an immutable commit SHA and
  checksum-verified before it runs (#618). `actionlint.yml` pulled
  `download-actionlint.bash` from the mutable `v1.7.12` tag — not a commit — and
  executed it with `bash`, so an upstream account compromise that force-moved
  that tag would have run attacker-chosen code on the runner with no diff review
  — the one third-party fetch in the repo that escaped the SHA-pinning
  discipline every `uses:` already follows. The URL now names the commit the tag
  pointed at, and the step verifies the download against a pinned SHA-256
  (failing loud via `sha256sum -c`) before executing it.
- The quarantine gate can read its own window again (#616). Both call sites ran
  the script without `--allow-env`, so
  `Deno.env.get("VIBE_BUMP_QUARANTINE_HOURS")` hit a permission error and the
  step exited 2 before age-checking a single package — the weekly bump's gate
  has never actually verified anything. Both now grant
  `--allow-env=VIBE_BUMP_QUARANTINE_HOURS`.
- Both CI supply-chain pins are now trackable and exact (#610, #612). The
  Semgrep job's container carried a bare digest, so Renovate's docker manager
  and Dependabot had no tag to resolve a bump from and the image would have
  stayed frozen at 1.163.0 for ever, missing later rule and CVE fixes; the tag
  now sits beside the digest (`semgrep/semgrep:1.163.0@sha256:7cad2b…`), which
  keeps the pull byte-for-byte immutable while restoring automated bumps. The
  Markdown Lint job installed `markdownlint-cli2` with no version, so the runner
  executed whatever the registry served at that moment — a `run:` block is not a
  manifest, so the repository's dependency quarantine never covered it; it is
  pinned to `@0.23.2`, matching NEAT-AI-Backpropagation and NEAT-AI-Lamarck.
- One inbound-allocation step rule for every walk (#598). The rule for turning a
  node's raw inbound edges into ranked attribution steps — build the allocation
  input, fetch the receiver's squash and recorded-activation envelope, keep only
  finite positive shares, cap at `maxInboundPerNode` — was copy-pasted across
  the bounded walk, the exhaustive DFS cache, the #559 benchmark and the
  exhaustive reference test. All four now call the shared, unit-tested
  `allocationStepsForNode` in `docs/shared/graph_analysis.js`, so the per-hop
  shares the exhaustive-parity test compares cannot silently drift apart.
- One status/progress widget controller for every view (#597). The Trace, DAG,
  Graph and Subgraph views each carried a private copy of the `setStatus` /
  `showProgress` / `updateProgress` / `hideProgress` quadruplet and the copies
  had drifted apart: the DAG and Subgraph views faked an unknown-size load with
  a static 35% bar (their CSS had no `.indeterminate` rule at all) while the
  other two pulsed. All four now construct the shared, unit-tested
  `docs/shared/progress_ui.js`, so an unknown-size load pulses everywhere and a
  non-finite percentage throws instead of painting `width: NaN%`.

- Starfield keyboard papercuts (#529). Typing a snapshot URL containing `w`,
  `a`, `s`, `d`, `q` or `e` into the graph view's header field no longer flies
  the camera away from the focused neuron, and a movement key held when the
  window loses focus (tab switch, or focus moving into a text field) is now
  released instead of leaving the camera drifting forever. The rules live in the
  new, unit-tested `docs/shared/keyboard_nav.js`.
- `scripts/verify_starfield_layout.ts` runs again (#529). Its browser-side
  predicates were passed to `waitForFunction` as source strings, which the graph
  view's `script-src 'self'` CSP blocks on every poll; they are now real
  functions, so the starfield's manual acceptance gate works instead of aborting
  with an `EvalError`.

- Issues tab no longer mis-reports absent (JSON `null`) `value` entries as
  "NaN/Infinity (exploding gradients)" (#507). JSON cannot carry non-finite
  numbers, so a `null` only ever means the value was not recorded because the
  error-attribution walk did not traverse that neuron. `computeNonFiniteIssues`
  now classifies each cell as finite, genuinely non-finite, or absent, and the
  viewer surfaces absent values as a plain factual "Values not recorded" row
  (e.g. `value not recorded for 197/200 observations`) instead of a false fault.

### Added

- **Browser code can be tested in a real browser (#717).**
  `scripts/browser_tests.py` runs `tests/browser/*_test.js` in a headless
  Chromium whose version and checksum are pinned in `quality/tools.json`. It
  runs in the quality gate. The number format tests are the first to move.
- Recorded the Rust build artefact audit for NEAT-AI #4212: Explore currently
  owns no Rust build outputs and needs no cleanup implementation.

- The 24-hour dependency quarantine now runs on pull requests (#616). The repo's
  primary supply-chain control was wired into the scheduled bump only, so a PR
  that hand-edited `deno.json`/`deno.lock` could adopt a package published
  minutes earlier and merge with every required check green —
  `dependency-review.yml` and `dependency-audit.yml` check disclosed advisories
  and licences, never publish recency. The new
  `.github/workflows/dependency-quarantine.yml` runs
  `scripts/jsr_quarantine_check.ts --lock deno.lock` on every PR and is listed
  in `.github/rulesets/develop.json` as a required status check.
- Resolved-lockfile mode in `scripts/jsr_quarantine_check.ts` (#616). The gate
  now age-checks the versions a branch actually resolves — transitive packages
  included, which never appear in `deno.json` — instead of only the newest
  release of each direct import, and fails closed when `deno.json` declares an
  import `deno.lock` does not resolve, so a stale lockfile cannot hide a new
  dependency.
- `deno.json` declares `minimumDependencyAge` (`P1D`, excluding the internal
  `@stsoftware`/`@stsoftwareau` scopes) (#616), so the policy is visible to
  Deno's own tooling and to a reviewer reading the manifest, not just to the
  gate script and a mutable repository variable.

- Inspectable folds in the Sankey view (#538). Selecting a folded "other" band
  now lists what the per-layer fold swallowed, weakest contribution first, with
  each member's share of the Score — and members carrying no flow at all are
  marked _dead_ rather than merely minor, so dead-zone discovery survives the
  readability fold. The ranking and paging are DOM-free
  (`rankFoldedTail`/`pageFoldedTail` in `docs/shared/sankey_flow.js`); the panel
  keeps one page of 50 in the DOM, so the published snapshot's 2,121-member fold
  lists instantly on a phone.
- Observation summary tooltips in every view (#521). Hovering an observation row
  now shows that input's `Tooltips.json` description alongside its label — in
  the Observation Contributions panel, the Observations dashboard, the
  impact/inbound breakdown rows and the graph explorer. Snapshot-embedded
  tooltips remain the source of truth; snapshots without them lazily fall back
  to the bundled `docs/tooltips.json`. Rows with no description keep their
  label-only tooltip.
- `SECURITY.md` supply-chain readiness runbook (#356) with a private disclosure
  contact (`security@stsoftware.com.au` / GitHub "Report a vulnerability") and
  an emergency dependency-bump procedure, plus a `tests/security_policy_test.ts`
  presence-and-structure check.
- `CONTRIBUTING.md` documenting the dev environment setup, the `Develop` branch
  workflow, the `./quality.sh` quality gate (fmt + lint + type check + tests),
  and the `docs/pr-summary-NNN.md` PR convention.
- `CHANGELOG.md` (this file) following the Keep a Changelog format, with an
  initial entry for `0.1.0`.

---

## [0.1.20] - 2026-05-27

### Changed

- `buildObservationContributionsHtml` now caps rendered rows to
  `min(topN, MAX_OBSERVATION_ROWS, inputs.length)` so the top-N stepper actually
  limits the number of visible rows rather than only toggling a CSS highlight
  (Issue #275).

---

## [0.1.19] - 2026-05-26

### Added

- `shouldCollapseTraceOverflow({ barWidth, childrenWidth, padding })` pure
  helper in `docs/shared/trace_header.js`; the overflow decision is now
  measurement-based rather than a hard-coded `(max-width: 639px)` media query,
  making it verifiable in unit tests without a DOM (Issue #246).
- `ResizeObserver` on `.traceBar` in `docs/app.js` (60 ms debounce,
  `window.resize` fallback) that sets
  `data-overflow-mode="inline" | "collapsed"` on `.traceOverflow` based on real
  child-width measurement (Issue #246).

### Changed

- `docs/styles.css` overflow wrapper now driven by `data-overflow-mode`
  attribute instead of a media query; popover behaviour, focus handling, and
  keyboard navigation in collapsed mode are unchanged (Issue #246).

### Removed

- Superseded JSR-only exports `parseJsrImports` and `checkQuarantine` from
  `scripts/jsr_quarantine_check.ts` (Issue #592). The gate's CLI entry has run
  the multi-registry pipeline (`parseImports` / `checkImportQuarantine`, which
  cover JSR, npm and deno.land/x) since #223; the legacy pair had no caller in
  the production path. Their tests were repointed at the surviving functions, so
  every JSR scenario stays covered.

---

## [0.1.18] - 2026-05-26

### Removed

- Dead `#tracePathScore` / `#tracePathScoreValue` plumbing from `docs/app.js`
  (element IDs that never existed in `docs/index.html`); the
  `updateTracePathScoreUI` function and its three call sites were silent no-ops
  in production (Issue #247).

---

## [0.1.17] - 2026-05-26

### Changed

- Synapse weight colour scale switched to a diverging red↔blue palette (positive
  weights → blue hue 225°, negative → red hue 15°, near-zero → neutral grey)
  with saturation ramping 0.10 → 0.95 for stronger end-to-end contrast (Issue
  #244).
- Inbound-synapses weight legend laid out as a single always-visible row on
  desktop (wraps below 639 px); swatch width increased from 18 px to 24 px;
  click-to-expand `<details>` removed so swatches are always visible.
- Legend labels reordered Strong − → Strong + to match a left-negative /
  right-positive number line.

---

## [0.1.16] - 2026-05-26

### Added

- Network-topology diagram is now click-to-pop-out: clicking the diagram
  background opens a landscape (16∶9) modal that re-renders the topology at a
  larger size, with focus trap, scroll lock, and focus restoration on close
  (Issue #241).
- New `docs/shared/topo_modal.js` controller (`createTopoModalController`) wires
  open/close/Escape/backdrop with the existing `modal_focus.js` helpers.
- `docs/index.html` gains the `.topoModalBackdrop` / `#topoModal` scaffold;
  `docs/styles.css` adds landscape sizing and `cursor: zoom-in` hint.

---

## [0.1.15] - 2026-05-26

### Added

- Inbound-synapses filter controls (Min alloc imp, Top K) are now displayed
  inline on the same header row as the heading, count badge, and Sort select on
  roomy viewports (≥640 px), replacing the previous `<details>` disclosure
  widget (Issue #245).
- A `ResizeObserver`-driven `syncFiltersModeFromMeasurement` helper in
  `docs/shared/filter_layout.js` switches the panel between
  `data-filters-mode="inline"` and `data-filters-mode="collapsed"` based on
  actual measured fit rather than a hard-coded breakpoint; falls back to the 639
  px `MOBILE_MAX` heuristic when `ResizeObserver` is unavailable.
- A "Filters" popover button (`#synapseFiltersToggle`) appears in collapsed mode
  and opens a focus-trapped popover with `aria-expanded` state, keyboard
  (Escape) and click-outside dismiss, and focus return to the trigger on close.

### Changed

- `#synapseFilterPanel` is reused in both inline and collapsed modes; input IDs
  (`#synapseMinAlloc`, `#synapseTopK`) are unchanged so existing wiring in
  `docs/app.js` continues to drive the inbound list without modification.

---

## [0.1.14] - 2026-05-26

### Added

- Inline legend below the topology diagram explaining dot size (log-scaled
  neuron count), link thickness (log-scaled synapse count), and link colour
  (diverging weight-sum red↔blue) with matching mini-swatches (Issue #240).
- Richer hover tooltips: layer dots surface the layer index and pluralised
  neuron count; inter-layer links surface the synapse count and `Σw` (two
  decimal places, sign preserved).
- Arrow-head polygon now shares the link's `<g class="topoLink">` tooltip group
  so hovering the arrow shows the same tooltip text as the link body.
- `topologyLegendHtml`, `formatDotTooltip`, `formatLinkTooltip`, and `pluralise`
  pure helpers in `docs/shared/topology_diagram.js` — DOM-free and reusable by
  the forthcoming pop-out modal (Issue #241).

---

## [0.1.13] - 2026-05-25

### Added

- Topology diagram dot radii now scale logarithmically with neuron count per
  layer; link thicknesses scale logarithmically with synapse count (Issue #239).
- Link colour, arrow heads, and skip arcs use `divergingWeightSumColourCss` —
  red for negative weight sums, neutral near zero, blue for positive.
- `topologyToSvgString` pure helper in `docs/shared/topology_diagram.js` —
  DOM-free and fully unit-testable; `renderTopologyDiagram` is now a thin
  DOM/event wrapper around it.
- SVG layout (`cy`, `svgH`, `padX`, `nodeSpacing`, label position, arc
  clearance) recomputed against the variable max radius so the largest dot is
  never clipped.
- `tests/topology_diagram_test.ts` — unit tests covering `topologyToSvgString`.

---

## [0.1.12] - 2026-05-25

### Added

- Observation contributions panel now ranks rows by `|score|` descending so the
  highest-impact inputs always appear first, regardless of caller-supplied order
  (Issue #243).
- `clampTopN(value)` pure helper — floors decimals, clamps to `[1, MAX_TOP_N]`,
  falls back to `DEFAULT_TOP_N` (10) for `NaN`/non-numeric input.
- `docs/shared/observation_contributions_storage.js` wraps `localStorage`
  get/set with try/catch so private-mode or quota-exceeded failures cannot break
  the panel.
- Top-N stepper (range 1–100, default 10) added to the Observation Contributions
  panel header; choice persists across reloads via `localStorage` under the key
  `obs-contrib.topN`.
- CSS accent-coloured left-border + tint for
  `.observationContributionsRow.top-influencer` rows, with a phone-viewport rule
  that wraps the stepper onto its own line.
- `docs/sw.js` updated to cache `observation_contributions_storage.js` so the
  panel stays functional offline.
- `tests/observation_contributions_test.ts` — unit tests covering `clampTopN`
  and `buildObservationContributionsHtml` sort order.

---

## [0.1.11] - 2026-05-25

### Added

- `weightSum` aggregate added to every `TopologyEdge` returned by
  `computeLayerTopology`, computed alongside the existing `count` (Issue #238).
- `docs/shared/scale.js` exporting
  `logScalePixels(value, maxValue, minPx, maxPx)` for log-compressed pixel
  sizing of topology edges.
- `divergingWeightSumColourCss(weightSum, maxAbsWeightSum)` export in
  `docs/shared/colour_maps.js` — a symmetric red ↔ grey ↔ blue palette with WCAG
  AA contrast on both light and dark theme backgrounds.

---

## [0.1.10] - 2026-05-25

### Added

- `docs/shared/number_format.js` shared module exporting `formatInteger`,
  `formatDecimal`, `formatLarge`, and `formatSigned` helpers, all using the
  `en-AU` locale for digit grouping and returning `"—"` for missing or
  non-finite inputs (Issue #242).
- Routed ad-hoc `toFixed` / `toLocaleString` call sites in `docs/app.js`,
  `docs/shared/trace_score.js`, and `docs/graph/graph.js` through the new
  helpers, homogenising numeric output across all browser locales.
- `tests/number_format_test.ts` — 19 unit tests covering the happy path, edge
  cases (0, negative, NaN, null, undefined, Infinity, large values), and locale
  grouping for each of the four helpers.

---

## [0.1.9] - 2026-05-25

### Added

- Content-Security-Policy `<meta>` tag added to each PWA entry HTML
  (`docs/index.html`, `docs/graph/index.html`, `docs/starfield/index.html`) with
  a strict `script-src 'self'` policy and `connect-src` mirroring the existing
  `ALLOWED_SNAPSHOT_ORIGINS` allowlist (Issue #218).
- Inline `<script type="module">` boot blocks extracted to dedicated
  `docs/boot.js`, `docs/graph/boot.js`, and `docs/starfield/boot.js` files so
  the CSP can enforce `script-src 'self'` without `'unsafe-inline'`.
- `X-Content-Type-Options: nosniff` and
  `Referrer-Policy: strict-origin-when-cross-origin` meta tags added to all
  three entry HTML files.

---

## [0.1.8] - 2026-05-25

### Changed

- Refreshed `deno.lock` via `deno cache --reload` after the Python Playwright
  port-out landed — removes four orphan `npm:playwright*` specifiers and bumps
  `jsr:@std/*` packages to their latest patch versions (Issue #228).

### Added

- `tests/deno_lock_playwright_test.ts`: regression tests that pin the
  single-language stack — asserts no orphan playwright specifiers in
  `deno.lock`, no Python files under `scripts/`, no Python project metadata at
  the repo root, and no Python Playwright install instructions in docs.

---

## [0.1.7] - 2026-05-25

### Changed

- Ported `scripts/generate_pwa_assets.py` to Deno TypeScript
  (`scripts/generate_pwa_assets.ts`) — removes the Python/Pillow dependency and
  aligns the icon-generation pipeline with the project's Deno-first toolchain
  (Issue #227). Uses jimp for pure-JS raster output (avoids `node_modules/`),
  generates `docs/icons/icon-source.png`, all 11 sized PNGs, and a
  multi-resolution `docs/favicon.ico` (16/32/48 px).

### Added

- `tests/generate_pwa_assets_check_test.ts`: regression tests covering
  `deno check`, bare specifiers, deterministic seed, all 11 icon sizes, every
  output filename, and removal of the Python script.

### Removed

- Deleted `scripts/generate_pwa_assets.py` — superseded by the Deno port above.

---

## [0.1.6] - 2026-05-24

### Changed

- Ported `scripts/capture_transition_evidence.py` to Deno TypeScript
  (`scripts/capture_transition_evidence.ts`) — removes the Python dependency and
  aligns the script with the project's Deno-first toolchain (Issue #226).

### Added

- `tests/capture_transition_evidence_check_test.ts`: unit tests for the ported
  transition-evidence capture script.

### Removed

- Deleted `scripts/capture_transition_evidence.py` — superseded by the Deno port
  above.

---

## [0.1.5] - 2026-05-24

### Changed

- Ported `scripts/verify_theme_layout.py` to Deno TypeScript
  (`scripts/verify_theme_layout.ts`) — removes the Python dependency and aligns
  the script with the project's Deno-first toolchain (Issue #225).

### Added

- `tests/verify_theme_layout_check_test.ts`: unit tests for the ported
  theme-layout verification logic.

### Removed

- Deleted `scripts/verify_theme_layout.py` — superseded by the Deno port above.

---

## [0.1.4] - 2026-05-24

### Changed

- Ported `scripts/verify_starfield_layout.py` to Deno TypeScript
  (`scripts/verify_starfield_layout.ts`) — removes the Python dependency and
  aligns the script with the project's Deno-first toolchain (Issue #224).

### Added

- `tests/verify_starfield_layout_check_test.ts`: unit tests for the ported
  starfield-layout verification logic.
- `deno.json` imports `npm:playwright` for headless browser automation used by
  the starfield layout verifier.

---

## [0.1.3] - 2026-05-24

### Security

- Widened `scripts/jsr_quarantine_check.ts` to gate **every** external ecosystem
  in `deno.json` `imports` — JSR, npm, and `deno.land/x` — and fail-closed on
  raw `https://`/`http://` tarball specifiers that cannot be age-checked (Issue
  #223, closes #216).
- The weekly upgrade workflow now allows the gate to reach `registry.npmjs.org`,
  `cdn.deno.land`, and `deno.land` in addition to `api.jsr.io`.

### Added

- `parseImportSpec` and `parseImports` in `scripts/jsr_quarantine_check.ts` now
  recognise `jsr:`, `npm:`, `deno.land/x/`, and raw `https://` specifiers.
- `fetchLatestVersionNpm` and `fetchLatestVersionDenoLandX` registry helpers for
  age-checking npm and deno.land/x packages.
- `isInternalImport` treats `@jsr/stsoftwareau__*` and `@stsoftwareau/*` npm
  packages as internal (no quarantine required).
- 14 new tests in `tests/jsr_quarantine_check_test.ts` covering each ecosystem,
  blocked/cleared classification, and fail-closed behaviour for raw URLs.

---

## [0.1.2] - 2026-05-24

### Added

- `quality` is now a **required status check** on the `Develop` branch (Issue
  #211): failures block PR merge instead of only showing a red tick.
- `.github/rulesets/develop.json`: settings-as-code mirror of the live GitHub
  Ruleset so branch-protection configuration is auditable in the repository.
- `tests/develop_ruleset_test.ts`: regression tests that pin the required-check
  list and catch accidental relaxation of the ruleset.
- README **Required checks** section under **Testing** explaining why the Merge
  button is disabled while Deno quality checks are red.

---

## [0.1.1] - 2026-05-24

### Security

- Hardened `.github/workflows/semver-bump.yml` against GH Actions
  script-injection: `${{ github.base_ref }}` is no longer interpolated directly
  into `run:` blocks — it is routed through `env: BASE_REF` and referenced as
  `"$BASE_REF"` (Issue #217).

### Added

- `tests/semver_bump_workflow_test.ts`: 6 tests verifying no direct
  `github.base_ref` / `github.head_ref` interpolation appears in any `run:`
  block, that `BASE_REF` is exposed via `env:`, and that no backslash-escaped
  quotes remain in `run:` blocks.

---

## [0.1.0] - 2025-12-19

The first tagged version of NEAT-AI Explore. This entry summarises the
capabilities present at `0.1.0` — earlier per-change history is preserved in the
git log and the `docs/pr-summary-*.md` files.

### Added

- **Trace Explorer** (`docs/index.html`): click an output neuron, follow inbound
  synapses upstream to observations, with a breadcrumb trail and sortable
  synapse rows (by `|weight|`, weight, or `|mean contribution|`).
- **Graph Explorer** (`docs/graph/index.html`): a 3D focus-centric neighbourhood
  view of the NEAT network, with desktop drag/zoom/WASD and touch (tap, long
  press, pinch, two-finger pan, swipe) controls.
- **Creature overview dashboard**: neuron/synapse counts, activation function
  distribution, network depth, and an interactive mini topology diagram.
- **Neuron detail cards**: type, squash (colour-coded badge), bias, impact
  score, recorded stats, inline activation sparkline, and error histogram.
- **Synapse colour coding**: green (excitatory), red (inhibitory), grey (weak),
  with a collapsible legend.
- **Reconstruction checks**: surfaces max value/activation deltas to flag
  recording or squash function mismatches.
- **Snapshot loading**: file picker, `?snapshotUrl=` / `?file=` parameters,
  `?snapshotUrlB64=` (base64url-encoded) for presigned URLs, transparent
  client-side gunzip via `DecompressionStream`, and a default snapshot
  auto-loaded when no query parameters are supplied.
- **PWA support**: `manifest.webmanifest`, service worker (`docs/sw.js`), icons
  and screenshots generated via `scripts/generate_pwa_assets.ts`.
- **Shared, DOM-free modules** under `docs/shared/` covering graph analysis,
  colour maps, snapshot loading, correlation, diagnostics scanning, sparklines,
  discovery, theme handling, touch gestures, and creature overview — each
  unit-tested in `tests/`.
- **Pure attribution modules** (`docs/impact_attribution.js`,
  `docs/impact_diagnostics.js`) imported by both the app and the test suite.
- **Tooling and CI**:
  - `quality.sh` (Deno fmt + lint + type check + test).
  - `.github/workflows/ci.yml`, `deno-quality.yml`, `markdown-lint.yml`,
    `shellcheck.yml`, `gitleaks.yml`, `dependency-review.yml`, `semgrep.yml`,
    `a11y.yml` (pa11y-ci against WCAG 2 AA), `deploy.yml` (GitHub Pages),
    `semver-bump.yml`, `upgrade-dependencies.yml`.
  - JSR quarantine gate (`scripts/jsr_quarantine_check.ts`) blocking
    freshly-published external dependencies during weekly upgrades.

### Security

- Snapshot loader rejects dangerous URL schemes (`javascript:`, `data:`) via
  `isDangerousUrlScheme` in `docs/shared/snapshot_loader.js`.
- Repository ships under the Apache Licence 2.0 (see `LICENSE`).

---

[Unreleased]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.6...HEAD
[0.1.6]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/stSoftwareAU/NEAT-AI-Explore/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/stSoftwareAU/NEAT-AI-Explore/releases/tag/v0.1.0
