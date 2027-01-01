# Contributing to NEAT-AI Explore

Thanks for your interest in NEAT-AI Explore — a static viewer for NEAT network
snapshots. This guide covers how to set up a local dev environment, the branch
model, and the conventions every PR is expected to follow.

> **🇦🇺 Note:** This project uses Australian English in code, comments, and
> documentation (e.g. `colour`, `behaviour`, `organisation`). CSS standards like
> `prefers-color-scheme` and JavaScript Web API names keep their original
> spelling.

---

## 🧰 Prerequisites

- A POSIX shell (`bash`) for running `quality.sh`.
- Python 3 (3.9 or later, standard library only) for the local server, the
  scripts and their tests. The tests of the workflows also need PyYAML
  (`python3 -m pip install pyyaml`).
- `curl` and `unzip`, which install the tools pinned in `quality/tools.json`:
  dprint, Biome, esbuild and the headless Chromium that the browser tests run
  in. They are kept in `~/.cache/neat-ai-explore`. They are built for Linux x64;
  on another host, name your own with `FORMAT_DPRINT`, `LINT_BIOME`,
  `LINK_ESBUILD` and `BROWSER_TESTS_CHROMIUM`.
  `python3 scripts/capture_screenshots.py`, which takes the PWA screenshots,
  uses the same Chromium.

No `node_modules`, no build step — the app is plain HTML/JS/CSS served from
`docs/`.

---

## 🚀 Local development

Serve the published folder (`docs/`) on port 8000:

```bash
./helpers/server.sh
```

Then open `http://localhost:8000`. See the [Quick Start](README.md#-quick-start)
section of the README for the available URL parameters (`?snapshotUrl=`,
`?snapshotUrlB64=`, etc.).

---

## 🌿 Branch model

- **Default branch**: `Develop`. All PRs target `Develop`.
- **Feature branches**: create a topic branch from `Develop`, e.g.
  `issue-NNN-short-slug`. Keep the branch focused on a single concern.
- **Deployment**: `.github/workflows/deploy.yml` publishes GitHub Pages from
  `Develop` through the `production` Environment. Its branch policy also applies
  to manual dispatches; select `Develop` when running the workflow manually.

```mermaid
gitGraph
    commit id: "Develop"
    branch issue-NNN-feature
    commit id: "work"
    commit id: "tests"
    checkout Develop
    merge issue-NNN-feature tag: "PR merged"
    commit id: "next change"
```

---

## ✅ Quality gate

Every PR must pass `./quality.sh` cleanly before review. The script runs:

1. `bash -n` and ShellCheck — the shell scripts. ShellCheck is skipped when it
   is not installed; CI always runs it.
2. `quality/format.sh --check` — formatting of every file, with the pinned
   dprint (run `quality/format.sh` to fix).
3. `quality/lint.sh` — linting of the JavaScript with the pinned Biome (config
   in [`biome.json`](biome.json)). A warning fails too.
4. `quality/link.sh` — bundles the published JavaScript with the pinned esbuild
   into a throwaway directory. It fails on a missing export, an import of a file
   that is not there and a syntax error.
5. `python3 scripts/vendored_libraries.py check` — every file in `docs/vendor/`
   matches its entry in the manifest.
6. `quality/python_tests.sh` — the Python tests (`tests/*_test.py`). It fails
   when a test fails and when it finds no tests.
7. `python3 scripts/browser_tests.py` — the browser tests
   (`tests/browser/*_test.js`) in the pinned Chromium.

Run locally (always redirect stdin on unattended machines):

```bash
./quality.sh < /dev/null
```

If a check fails, fix the underlying issue rather than excluding files or
loosening the rule. The exclusions in `biome.json` and `dprint.json` are
intentionally narrow (vendor bundles and a small set of browser-only entry
points).

---

## 🧪 Tests

- Tests live in `tests/`.
  - Tests of browser code are `tests/browser/<name>_test.js`. See
    [Browser tests](#browser-tests).
  - Tests of the Python scripts and the workflows are `tests/<name>_test.py`,
    written with the standard library's `unittest`. PyYAML is the one package
    they use beyond it, only to read the workflows
    (`tests/workflow_helpers.py`).
- Write **"what" tests**: import a module, call a function with known inputs,
  and assert on the result. Do **not** write tests that read source files as
  text and grep for implementation patterns — those break on any refactor and
  verify nothing useful.
- Test browser-only code (DOM, WebGL, Service Worker) in the browser. Never fake
  it.
- See the README's [Testable Modules](README.md#what-can-be-unit-tested) table
  for the canonical list of pure, DOM-free modules.

```bash
# Run all tests
quality/python_tests.sh
python3 scripts/browser_tests.py

# Run a single test file
python3 tests/server_test.py
python3 scripts/browser_tests.py tests/browser/number_format_test.js

# Run a single Python test
python3 tests/server_test.py Server.test_takes_the_directory_from_serve_dir

# Auto-fix formatting before committing
quality/format.sh
```

### Browser tests

`scripts/browser_tests.py` serves the repository on a free local port and opens
every `tests/browser/**/*_test.js` in a page of its own. A new file is found by
its name; there is no list to edit. A file looks like this:

```js
import { test } from "./harness.js";
import { assertEquals } from "./test_helpers.js";
import { loadIndexDocument } from "./dom_helpers.js";
import { formatInteger } from "../../docs/shared/number_format.js";

test("formatInteger groups thousands", () => {
  assertEquals(formatInteger(12345), "12,345");
});

test("the published page has a title", async () => {
  assertEquals((await loadIndexDocument()).title !== "", true);
});
```

- A case fails when it throws, when a promise it returns rejects, and when it
  leaves an error or a rejection that nothing handles.
- A file fails when it does not load, registers no case, or does not report
  within 30 seconds (`--timeout SECONDS`).
- The page can load only what the repository serves. No other host resolves.
- `quality/tools.json` pins the browser: version, address, SHA-256 and release
  date. `quality/install_tool.sh chromium` installs it and refuses any other
  file. To move to a new release, change those four fields together. dprint, its
  plugins, Biome and esbuild are pinned there in the same way.

---

## 📝 PR conventions

Every PR ships a Markdown summary at `docs/pr-summary-NNN.md`, where `NNN` is
the issue number the PR closes. This file is committed alongside the change and
is also used as the PR body.

The summary must include:

1. **Summary** — what changed and why, including a GitHub closing keyword (e.g.
   `Closes #NNN`).
2. **Evidence** — appropriate to the change:
   - UI changes: a screenshot (saved under `docs/evidence/`).
   - Performance changes: before/after benchmark numbers.
   - Backend/CLI/docs: tests or command output that verify the change.
3. **Test Plan** — the tests added or modified, and any manual verification.

For architectural, workflow, or sequence-of-events changes include a **Mermaid**
diagram (`flowchart`, `sequenceDiagram`, `stateDiagram`, `gitGraph`, ...).
GitHub renders Mermaid blocks natively.

### Versioning

- `version.json` is the source of truth for the SemVer string.
- The `.github/workflows/semver-bump.yml` action auto-increments the **patch**
  version on PRs that don't update `version.json` themselves. Bump
  **minor**/**major** manually when the change warrants it. When
  `update-version` fails because the
  [push App](README.md#version-bump-credentials) is not available, raise the
  patch yourself in the PR.
- **The version must never go backwards.** A PR whose version is strictly
  _lower_ than `origin/Develop` fails CI — it is not treated as a deliberate
  bump. This catches the merge conflict that silently resolves `version.json` in
  favour of Develop's older token. Equal versions still auto-patch-bump;
  versions ahead of Develop are accepted as-is. Check locally with:

  ```bash
  python3 scripts/check_version_no_downgrade.py --base-ref origin/Develop
  ```

- Add an entry to [`CHANGELOG.md`](CHANGELOG.md) under `## [Unreleased]` (or a
  new version heading) describing the user-visible effect of your change. The
  format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

### Commit messages

- Reference the issue number in the body (e.g. `Refs #207`, `Closes #207`).
- Keep the subject line short and imperative.
- Group related changes into a single commit where practical; avoid mixing
  unrelated refactors with feature work.

---

## 🔒 Security and supply chain

- Do not commit secrets, dotenv files, or `*.config*.json`. The repo's
  `.gitignore` and pre-commit safety net block hidden paths by default.
- A tool or a browser library is pinned to one release by version, SHA-256 and
  release date. The required `dependency-quarantine` check
  (`scripts/pin_quarantine_check.py`) blocks a release that is less than
  `VIBE_BUMP_QUARANTINE_HOURS` (default 24) old. See
  [`SECURITY.md`](SECURITY.md#-emergency-dependency-bump) for an urgent fix.
- To update a tool, change its entry in `quality/tools.json`: the version, the
  address, the SHA-256 of the download and the release date.
- To add or update a browser library, put its file in `docs/vendor/` and its
  release, licence and SHA-256 in `docs/vendor/manifest.json`. Then run
  `python3 scripts/vendored_libraries.py check`; CI runs it on every pull
  request.
- GitHub Actions are pinned to commit SHAs, not floating tags. Keep them that
  way.

---

## 🙋 Getting help

Open a GitHub issue with the `question` label (or comment on an existing issue).
For larger design conversations, sketch a Mermaid diagram in the issue body — a
picture saves a thousand words.
