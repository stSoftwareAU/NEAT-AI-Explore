![NEAT-AI Explore](https://raw.githubusercontent.com/stSoftwareAU/NEAT-AI/Develop/docs/brand/social-previews/neat-ai-explore.png)

# 🧠 NEAT-AI Explore

[![Licence: Apache 2.0](https://img.shields.io/badge/Licence-Apache%202.0-blue.svg)](LICENSE)
[![GitHub Pages](https://img.shields.io/badge/Demo-GitHub%20Pages-brightgreen)](https://stsoftwareau.github.io/NEAT-AI-Explore/)
[![Deno](https://img.shields.io/badge/Tests-Deno-000000?logo=deno)](https://deno.com/)
[![Version](https://img.shields.io/badge/Version-0.1.0-orange)](version.json)

A static HTML/JS/CSS viewer for exploring a **NEAT network snapshot** (neurons,
synapses, impacts, and recorded activations). This is a debug tool for
investigating why discovery candidates fail or succeed.

---

## 🚀 Try it now (example snapshot)

- **Trace explorer**:
  [Open Explorer on GitHub Pages](https://stsoftwareau.github.io/NEAT-AI-Explore/)
- **Graph explorer (3D neighbourhood view)**:
  [Open Graph Explorer on GitHub Pages](https://stsoftwareau.github.io/NEAT-AI-Explore/graph/)
- **Snapshot repo (default example snapshot)**:
  [NEAT-AI-Snapshot](https://github.com/stSoftwareAU/NEAT-AI-Snapshot)
  (published via GitHub Pages as
  `https://stsoftwareau.github.io/NEAT-AI-Snapshot/`)

Both views **auto-load the default snapshot** on first open, so you can click
straight in.

---

## 📱 GitHub Pages + PWA

This repo is configured to deploy a **Progressive Web App (PWA)** to **GitHub
Pages**. The published site lives in `docs/` (mirrors the approach used in
`../GRQ-health`).

- **Published folder**: `docs/` (contains `index.html`, `app.js`, `styles.css`,
  etc.)
- **PWA files**: `docs/manifest.webmanifest`, `docs/sw.js`, `docs/icons/*`,
  `docs/screenshots/*`
- **Shared JS modules**: `docs/impact_attribution.js` and
  `docs/impact_diagnostics.js` are the single source of truth (imported by both
  the app and tests)
- **Deploy workflow**: `.github/workflows/deploy.yml` deploys through the
  `production` Environment, whose branch policy permits only the default branch,
  `Develop`. Pushes matching its path filters deploy automatically; manual
  `workflow_dispatch` runs must also target `Develop`. Pages authentication
  retains `contents: read`, `pages: write` and `id-token: write`.
  `tests/workflow_deploy_environment_test.py` validates the Environment binding,
  Develop push trigger, path filters, manual trigger and authentication
  permissions.
- **Workflow lint gate**: `.github/workflows/actionlint.yml` runs
  [`actionlint`](https://github.com/rhysd/actionlint) over every
  `.github/workflows/*.yml` file on each pull request and `Develop` push, so bad
  `${{ }}` expressions, undefined `needs:`, invalid event filters and shellcheck
  issues in `run:` blocks fail the build instead of landing silently. The linter
  binary is pinned to a fixed release for reproducibility, and its install
  script is fetched from an immutable upstream commit SHA and checked against a
  pinned SHA-256 before it is executed (#618) — a moved tag or a substituted
  response fails the step instead of running.
- **Bash syntax gate**: `.github/workflows/bash-syntax.yml` invokes the
  committed gate script `quality/bash_syntax.sh`, which runs `bash -n` (a
  parse-only no-op) over every `*.sh` file on each pull request. Bash has no
  compile step, so an unparseable script would otherwise land on the default
  branch unnoticed; this gate fails the build the moment a syntax error appears.
  `quality.sh` runs the same gate locally for parity (#479).
- **ShellCheck gate**: `.github/workflows/shellcheck.yml` invokes the committed
  gate script `quality/shellcheck.sh`, which runs
  [`shellcheck`](https://github.com/koalaman/shellcheck) over every `*.sh` file
  on each pull request. `bash -n` only catches parse errors, so common mistakes
  — unquoted expansions, undefined variables — would otherwise slip through;
  this gate fails the build (at `warning` severity) the moment a finding
  appears. `quality.sh` runs the same gate locally for parity (#480).
- **Secret-scan gate**: `.github/workflows/gitleaks.yml` scans the commits of
  every pull request for secrets, through NEAT-AI-core's shared action pinned to
  a core commit SHA (NEAT-AI-core#1116). The one gitleaks version the family
  runs lives there. It is the free, open-source program and needs no licence or
  secret, so Dependabot's pull requests are scanned the same way. A scan that
  cannot see the pull request's commits fails the step.
- **Accessibility workflow**: `.github/workflows/a11y.yml` runs
  [`pa11y-ci`](https://github.com/pa11y/pa11y-ci) against the Explorer, Graph
  and Starfield pages on every pull request, with `docs/` served by
  `helpers/server.py`. A first `changes` step skips the install and scan when
  the diff touches none of `docs/`, `pa11yci.json`, `helpers/server.py` or the
  workflow itself, so the required `a11y` check still reports on every PR
  (#652). The configuration lives in `pa11yci.json` and targets the WCAG 2 AA
  standard, so regressions in labels, contrast, focus traps or ARIA usage are
  caught before they reach GitHub Pages. Only the `pa11y-ci` CLI is installed,
  at an exact pinned version, so a freshly published release cannot execute on
  the runner unreviewed (#617); bump the pin deliberately.
- **Auto-bump workflow**: `.github/workflows/upgrade-dependencies.yml` runs
  weekly (Mondays 06:00 UTC, plus `workflow_dispatch`), invokes
  `deno outdated --update --latest`, and opens a PR against `Develop` with the
  dry-run log embedded in the body. Modelled on NEAT-AI-core's Cargo upgrade
  workflow. Before the upgrade runs, `scripts/jsr_quarantine_check.ts` queries
  the JSR registry for each external import's latest publication time and aborts
  the job if any package is younger than `VIBE_BUMP_QUARANTINE_HOURS` (default
  24h) — closing the cron-window exposure to freshly-published malicious
  versions. Our own `@stsoftware` and `@stsoftwareau` scopes bypass the gate: a
  new release is how a fix reaches this repository
  (NEAT-AI-Backpropagation#261).
- **PR quarantine of pinned files**: the same required check,
  `dependency-quarantine`, also runs `scripts/pin_quarantine_check.py`. It
  applies the window to the tools in `quality/tools.json` and the browser
  libraries in `docs/vendor/manifest.json`, by the release date beside each pin.
  The hours count from the end of that day in UTC. A pin without a version, a
  checksum or a release date fails too.
- **PR dependency quarantine**: `.github/workflows/dependency-quarantine.yml`
  runs `scripts/jsr_quarantine_check.ts --lock deno.lock` on every pull request.
  It is a required status check on both the `Develop` and
  `Vibe Coder milestone branches` rulesets (#661), so a PR whose dependencies
  fail the publish-age check cannot merge. The scheduled gate above only guards
  the weekly bump, so a PR that hand-edited `deno.json`/`deno.lock` could adopt
  a package published minutes earlier with no publish-age check at all (#616).
  The PR gate ages the versions the branch actually **resolves** — transitive
  packages included — rather than the newest release on the registry, so an
  unrelated PR is unaffected by someone else publishing today. It also fails
  closed when `deno.json` declares an import `deno.lock` never resolved, so a
  stale lockfile cannot hide a new dependency. `deno.json`'s
  `minimumDependencyAge` (`P1D`, excluding our own `@stsoftware` and
  `@stsoftwareau` scopes) states the same floor declaratively for Deno's own
  tooling.
- **Dependency audit workflow**: `.github/workflows/dependency-audit.yml` runs
  Deno's native `deno audit` over the resolved lockfile (`deno.lock`) on a
  weekly schedule (Mondays 07:00 UTC, one hour ahead of the upgrade cron) and on
  every pull request. `dependency-review.yml` only inspects the diff of an
  incoming change, so it never re-evaluates the standing tree; this scheduled
  scan surfaces a freshly-disclosed advisory against an already-merged (possibly
  transitive) dependency without waiting for the next bump (#355).
- **Vendored libraries and SBOM**: `docs/vendor/manifest.json` lists every
  library in `docs/vendor/` with its version, source, licence, release date and
  SHA-256. `scripts/vendored_libraries.py check` runs in the `Quality Gate` job
  and fails when a file is not listed, a listed file is absent or a checksum
  differs. `.github/workflows/deploy.yml` runs the same check, writes a
  CycloneDX 1.5 Software Bill of Materials (`sbom.cdx.json`) from the list and
  uploads it as a build artefact, so a later advisory can be matched against
  exactly what was deployed (#358, #735).
- **Deno dependency cache**: every `denoland/setup-deno` step sets
  `cache: true`, so `DENO_DIR` is cached under a key ending in the `deno.lock`
  hash and restored from the `deno-cache-<os>-<arch>` prefix on a miss — PR runs
  start warm instead of re-downloading the whole dependency graph. Keying
  strictly on the lockfile is what stops the cache going stale, so
  `tests/workflow_deno_cache_test.ts` refuses both a missing `cache:` and a
  `cache-hash` override (#653).

### Adding a new entry page

Each view under `docs/` (`graph/`, `dag/`, `subgraph/`, `starfield/`,
`compare/`, `sankey/`) serves its own `index.html` app shell, so a new page must
be registered in three places or it deploys broken (#549):

1. `ENTRY_PAGE_DIRS` in `docs/sw.js` — navigation routing. Without it the
   Service Worker serves the root Explorer shell, whose relative asset URLs then
   404 under the new path.
2. `STATIC_FILES` in `docs/sw.js` — precache, so the page (and its page-local
   and shared modules) work offline and are invalidated on deploy.
3. The `files` list in `scripts/inject_build_id.py` — otherwise the literal
   `__BUILD_ID__` placeholder ships to production.

`tests/entry_page_pwa_wiring_test.py` discovers the entry pages from the
filesystem and fails `./quality.sh` (and CI) when the last two are missing. It
also asks for the page's name in `tests/browser/entry_pages.json`, which is what
`tests/browser/entry_page_pwa_wiring_test.js` checks the routing with.

```mermaid
flowchart LR
    new["docs/&lt;page&gt;/index.html"] --> gate{{"entry_page_pwa_wiring_test<br/>(.py and .js)"}}
    gate --> nav["sw.js ENTRY_PAGE_DIRS<br/>(navigation routing)"]
    gate --> pre["sw.js STATIC_FILES<br/>(precache)"]
    gate --> bid["inject_build_id.py<br/>(__BUILD_ID__)"]
    nav --> ok["✅ deploy serves the right shell"]
    pre --> ok
    bid --> ok
```

---

## 🏗️ Architecture Overview

```mermaid
graph TD
    subgraph repo["📁 Repository"]
        direction TB
        subgraph docs_dir["docs/ — Published PWA"]
            direction TB
            index["index.html<br/>(Trace Explorer)"]
            appjs["app.js"]
            styles["styles.css"]
            sw["sw.js<br/>(Service Worker)"]
            manifest["manifest.webmanifest"]

            subgraph shared["shared/ — Reusable Modules"]
                direction TB
                snap_loader["snapshot_loader.js"]
                graph_analysis["graph_analysis.js"]
                colour_maps["colour_maps.js"]
                creature_overview["creature_overview.js"]
                theme_mod["theme.js"]
                correlation["correlation.js"]
                diagnostics["diagnostics_scan.js"]
                sparkline["sparkline.js"]
                discovery["discovery.js"]
            end

            impact_attr["impact_attribution.js"]
            impact_diag["impact_diagnostics.js"]

            subgraph graph_dir["graph/ — 3D Explorer"]
                graph_html["index.html"]
                graph_js["graph.js"]
                graph_css["graph.css"]
            end
        end

        subgraph tests_dir["tests/ — Deno Tests"]
            test_files["*_test.ts files"]
        end

        quality["quality.sh"]
    end

    index --> appjs
    appjs --> shared
    appjs --> impact_attr
    appjs --> impact_diag
    graph_js --> shared
    test_files -.->|import & test| shared
    test_files -.->|import & test| impact_attr
    test_files -.->|import & test| impact_diag
    quality -.->|fmt + lint + test| tests_dir

    style docs_dir fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    style shared fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    style graph_dir fill:#fff3e0,stroke:#e65100,color:#bf360c
    style tests_dir fill:#fce4ec,stroke:#c62828,color:#b71c1c
    style quality fill:#f3e5f5,stroke:#6a1b9a,color:#4a148c
```

---

## 🔖 Versioning (SemVer)

This repo uses **Semantic Versioning** (**SemVer**, `MAJOR.MINOR.PATCH`) as the
human-facing version number. See [SemVer](https://semver.org/).

- **Source of truth**: `version.json`
- **PR automation**: if a PR targets `Develop` and does not change
  `version.json`, a GitHub Action will automatically bump the **patch** version
  and push it to the PR branch.
- **Deploy cache busting**: GitHub Pages deploy replaces a `__BUILD_ID__`
  placeholder in `docs/index.html` and `docs/sw.js` with the commit SHA, so
  users receive updated assets without needing to clear caches.

---

## ⚡ Quick Start

1. **Export a snapshot** from NEAT-AI-Discovery using
   `export_visualisation_snapshot`:

   ```json
   {
     "parquetFile": "/path/to/records.parquet",
     "creature": { ... },
     "outFile": "./snapshot.json"
   }
   ```

2. **Serve the `docs/` folder** with any HTTP server:

   ```bash
   cd docs
   python3 -m http.server 8000
   ```

3. **Open in browser**: `http://localhost:8000`

4. **Load your snapshot**:
   - Use the file picker to load a local JSON file
   - Or use `?snapshotUrl=./snapshot.json` (alias: `?file=...`)
   - For presigned URLs (recommended): use
     `?snapshotUrlB64=<base64url(utf8(url))>`
   - Or copy your snapshot to `docs/` and click "Fetch" with the default path

### Default snapshot (PWA-friendly)

When opened with **no query parameters**, the app now **auto-loads** the default
snapshot URL (hosted via GitHub Pages). This makes the installed PWA usable on
iPhone/iPad without needing the file picker.

### Tooltips (single-file snapshots)

The viewer can display human-friendly observation names and descriptions using a
`tooltips` object embedded in the snapshot (e.g.
`snapshot.tooltips["input-0"] = { label, description }`). This avoids needing a
separate `Tooltips.json` file.

Optional fields:

- **group**: a short group name used for clustering/summary in the Observations
  dashboard (e.g. `macro`, `rates`, `equities`). Example:
  `snapshot.tooltips["input-0"] = { label, description, group: "rates" }`.

#### Observation summary on hover (Issue #521)

Every surface that renders an observation label shows that observation's
`description` on mouse-over — the Observation Contributions panel, the
Observations dashboard, the impact/inbound breakdown rows, the trace breadcrumb,
and the graph explorer's labels, focus badge and HUD. Where no description
exists the label alone remains the tooltip. Touch devices reuse the existing tap
/ long-press tooltip patterns.

Snapshot descriptions are always the source of truth, so the viewer works for
non-GRQ networks. Snapshots generated before GRQ embedded `Tooltips.json` carry
no descriptions; for those, the viewer lazily fetches the bundled copy at
`docs/tooltips.json`. The bundle is ~430 KB, so it is **not** precached — a
snapshot with its own tooltips never downloads it.

```mermaid
flowchart LR
    S[snapshot.tooltips] --> E[extractTooltips]
    E --> D{any descriptions?}
    D -- yes --> M[uuidToDescription]
    D -- no --> F[fetch docs/tooltips.json]
    F --> M
    M --> T[buildObservationTooltip]
    T --> R["row title = label — description"]
```

### ☁️ Loading snapshots from S3 (presigned URLs)

If you load a snapshot via a presigned S3 URL from GitHub Pages, the S3 bucket
must allow **CORS** for the GitHub Pages origin, otherwise the browser will
block the request.

- **Allowed origin**: `https://stsoftwareau.github.io`
- **Allowed methods**: `GET`, `HEAD`
- **Allowed headers**: `*`

> **💡 Tip:** If you upload `snapshot.json.gz`, either set object metadata
> `Content-Encoding: gzip` and `Content-Type: application/json` so browsers
> transparently decompress, _or_ ensure your browser supports
> `DecompressionStream` (the app will decompress `.gz` client-side when
> possible).

---

## ✨ Features

- **Creature overview dashboard**: After loading a snapshot, see an at-a-glance
  summary of the neural network — neuron/synapse counts, activation function
  distribution, network depth, and an interactive mini topology diagram. Click
  any layer to navigate into the trace explorer.
- **Trace explorer**: Click an output neuron → see inbound synapses → click to
  go upstream toward observations → repeat until you reach inputs. Builds a
  breadcrumb trail.
- **Synapse Sorting**: Sort inbound synapses by |weight|, weight, or |mean
  contribution|.
- **Synapse Colour Coding**: Synapse edges and rows are colour-coded by weight
  strength — green for excitatory (positive), red for inhibitory (negative),
  grey for weak/near-zero. A collapsible colour legend explains the scale.
- **Neuron Detail Cards**: Shows type, squash (colour-coded badge), bias, impact
  score, and recorded stats in themed card components with inline sparkline
  charts for activation history and error distribution histograms.
- **Reconstruction Checks**: If enabled in export, shows max value/activation
  deltas to identify recording or squash function mismatches.
- **Graph explorer**: A 3D neighbourhood view of the NEAT network to build
  intuition about local connectivity and high-impact pathways.
- **Resizable panels (remembered per device)**: Drag the divider between the
  neuron-detail and inbound-synapse panels to rebalance the explorer, and drag
  the edge handle on the graph view's Focus/Legend overlays to widen them. Works
  with both mouse and touch. Each size is saved to `localStorage` and restored
  on the next visit (clamped to the current viewport), and a
  double-click/double-tap on a divider or handle resets it to the default.

---

## 🔍 What the Explorer shows (example snapshot)

The published app auto-loads a default snapshot (hosted separately so this repo
doesn't churn with large snapshot artefacts).

Some interesting findings from that snapshot:

- **output-0 is dominated by a single upstream hidden neuron**:
  `hidden-discovery-739a5119-b981-4ae6-91d1-ca8cc33abc5a → output-0` receives
  ~74.6% of the inbound allocated impact (using the viewer's heuristic
  allocation).
- **A second hidden neuron is the next biggest contributor**:
  `hidden-discovery-6aae3201-115b-4dc4-beee-2d7428399e14 → output-0` receives
  ~14.1% of the inbound allocated impact.
- **There are prunable candidates**: ~7.6% of non-input neurons have exported
  impact < 1e-8 (highlighted as "suspicious" in the UI).

Snapshot metadata:

- **exportedAt**: 20251219T043800Z
- **discoveryVersion**: 0.2.12
- **Network size**: 471 neurons, 16,719 synapses

---

## 📱 Responsiveness (PWA screenshots)

These screenshots are generated from a real browser at iPhone/iPad/desktop
viewports (see `scripts/capture_screenshots.py`).

### iPhone (neurons)

![iPhone screenshot](docs/screenshots/iphone-screenshot.png)

### iPhone (inbound impact allocation modal)

![iPhone inbound modal](docs/screenshots/iphone-inbound-modal.png)

### iPad (neurons)

![iPad screenshot](docs/screenshots/ipad-screenshot.png)

### iPad (inbound impact allocation modal)

![iPad inbound modal](docs/screenshots/ipad-inbound-modal.png)

### Desktop (inbound impact allocation modal)

![Desktop inbound modal](docs/screenshots/desktop-inbound-modal.png)

---

## 🎮 Graph explorer (3D neighbourhood view)

The graph explorer is an intuition-building alternative visualisation for large
NEAT networks.

- **Entry point**: `docs/graph/index.html`
- **Controls**:
  - Drag to look
  - Mouse wheel to zoom
  - WASD / arrow keys to fly
  - Click a neuron to focus it (HUD shows key properties + flags)
  - **Touch**: single tap to focus (with ripple), long press for tooltip, pinch
    to zoom toward midpoint, two-finger pan with momentum, swipe left/right to
    cycle neurons in the trace path
- **Layout**: focus-centric neighbourhood view (directly linked neurons are
  closest; moving focus recomputes the local neighbourhood layout)
- **Legend**: includes mapping notes (size/colour/bias/degree)

### Graph explorer (desktop)

![Graph explorer desktop](docs/screenshots/graph-desktop.png)

### Graph explorer (click-to-focus HUD)

![Graph explorer focus HUD](docs/screenshots/graph-desktop-focus.png)

### Graph explorer (tilt + zoom)

![Graph explorer tilt](docs/screenshots/graph-desktop-tilt.png)

### Aggregated layered graph model (data foundation)

`docs/shared/aggregated_graph_model.js` is the DOM-free model that new graph
views consume instead of the raw graph. At the default snapshot scale (2,461
inputs, 1,655 hidden neurons, 21,492 synapses) a node-per-neuron rendering is
unreadable, so the model aggregates first and returns
`{ nodes, edges, layers, families, meta }`.

```mermaid
flowchart LR
    S[snapshot] --> N[normaliseCreature]
    N --> R["computeReachableToOutputs<br/>drop dead neurons"]
    R --> L["assignNeuronLayers<br/>topological ranks"]
    L --> I["impact_attribution<br/>per-node + per-edge impact"]
    I --> F["observation_families<br/>group the inputs"]
    F --> C{"impact ≥<br/>collapseThreshold?"}
    C -- yes --> K["neuron:UUID"]
    C -- no --> X["collapsed:layer-N"]
    K --> M["{ nodes, edges, layers, families }"]
    X --> M
```

- **Families** — inputs bucket by their tooltip `group`, falling back to the
  label's **leading subject token**, then to `ungrouped` (Issue #539). The
  published snapshot supplies no `group` metadata, so the fallback does all the
  work there: `close-best-fit-30-7`, `EMVMACROTRADE mean 9M` and
  `P/E ratio (TTM)` group as `close`, `emvmacrotrade` and `p-e`, collapsing
  2,132 singleton families to 232 real ones. `/` is deliberately not a token
  boundary so ratio labels keep their identity.
- **Layers** — a longest-path Kahn sweep; recurrent networks still terminate,
  and output neurons are pinned to the final layer.
- **Impact** — exported `derived.impactsByNeuronUuid` values win; anything
  missing (inputs, typically) is propagated back from the outputs through the
  inbound allocation shares.
- **Collapse** — `collapseThreshold` (default 1% of the strongest neuron) folds
  weak neurons into a per-layer aggregate. Every aggregate node keeps its
  `members` and a stable `id`, so a later per-stock view can re-expand or
  re-weight it without a rewrite.

### Sankey contribution-flow view (Issue #526)

`docs/sankey/` is a candidate replacement graph view that draws contribution
**flow** rather than nodes and edges. It consumes the aggregated layered graph
model and turns it into a **conserved** Sankey: the band into the output is the
Score, and every upstream band is proportional to the contribution that reaches
it. That makes "how does the Score decompose across observation families?" a
proportional, phone-friendly picture — the primary strength of a Sankey — while
thin/absent bands surface dead zones and a single family's band traces forward
to the output.

- **Entry point**: `docs/sankey/index.html` (linked from the trace explorer's
  overflow menu, alongside the 3D graph).
- **Conserved flow** — `buildSankeyFlow` seeds each output with its impact and
  walks layers back-to-front, splitting each node's throughput across its
  inbound edges by contribution (`sankey_flow.js`). Every node's inbound bands
  therefore sum to its outbound bands, so the layer-0 family bands sum back to
  the Score.
- **Aggregation-first** — the model already collapses low-impact hidden neurons;
  the view additionally folds each layer's low-contribution tail into one
  per-layer "other" node (`maxNodesPerLayer`), so the diagram stays legible.
  Since #539 the layer-0 bands it ranks are genuine observation families (232 on
  the published snapshot) rather than single observations, so the bands read as
  family contributions to the Score.
- **Inspectable folds (Issue #538)** — the fold is what keeps the diagram
  readable, but it also hides the thin/absent flows a viewer hunting **dead
  zones** is looking for. Selecting an "other" node lists what it swallowed,
  **weakest first**, with each member's share of the Score; members carrying no
  flow at all are marked _dead_ rather than merely minor. `rankFoldedTail` and
  `pageFoldedTail` (`sankey_flow.js`) are DOM-free and unit-tested; the panel
  (`docs/sankey/fold_panel.js`) keeps exactly one page in the DOM, so a
  2,121-member fold does not lock up a phone.
- **Tooltips** reuse the #521 observation-summary format
  (`buildObservationTooltip`).
- **Touch tooltips (Issue #536)** — native SVG `<title>` only renders on hover,
  so the same tooltip string is also driven into the `#tooltip` panel on tap and
  on keyboard focus (`docs/sankey/tooltip_panel.js`). The panel is clamped
  inside the viewport, and dismisses on tap-away, `Escape`, or blur. Hover and
  the screen-reader `aria-label` are untouched — this is additive.
- **Phone layout (Issue #540, #552)** — a phone gets a _different_ layout, not
  the desktop canvas shrunk: under half the per-layer fold budget (5 vs 12, so
  each band is roughly twice as tall and its label survives), thicker band and
  node floors, shorter labels, and width-based `@media` rules that reflow the
  header, legend and meta line. The published snapshot lays out as 33 layers, so
  the phone opens on one **full-height screenful** of that strip and pans,
  rather than fitting the whole illegible thing on screen. Pinch, drag, wheel,
  the `+`/`−`/`Reset` buttons and the `+`, `−`, `0` and arrow keys all drive the
  same `viewBox` window (`docs/shared/viewbox_zoom.js`,
  `docs/sankey/zoom_pan.js`), so magnifying is never touch-only. The desktop
  layout is unchanged.
- **Band geometry (Issue #552)** — bands are drawn as filled ribbon **polygons**
  (`computeSankeyGeometry` in `docs/shared/sankey_layout.js`), not stroked cubic
  centre-lines, so a thick band cannot balloon into a lens/blob at phone width.
  The shared vertical scale is also reconciled with the per-band and per-node
  `minBand` floors: node heights cover their stacked ports and the scale shrinks
  until every floored column fits, so a hub's bands stay inside its bar and
  never spill past the top of the canvas.

```mermaid
stateDiagram-v2
    [*] --> Hidden
    Hidden --> Shown: tap / focus a node or band
    Shown --> Shown: tap another node or band
    Shown --> Hidden: tap away · Escape · blur · re-render
```

```mermaid
flowchart TD
    W["viewport width"] --> B{"≤ 640px?"}
    B -->|yes| P["phone layout<br/>5 per layer · 3px bands · 12-char labels"]
    B -->|no| D["desktop layout<br/>12 per layer · 1.5px bands · 22-char labels"]
    P --> G["computeSankeyGeometry<br/>docs/shared/sankey_layout.js"]
    D --> G
    G --> S["SVG"]
    P --> Z["open on a full-height screenful<br/>pinch · drag · +/−/0 · arrows"]
    D --> F["open on the whole diagram"]
    Z --> S
    F --> S
```

```mermaid
flowchart LR
    S[snapshot] --> M["buildAggregatedGraphModel<br/>aggregate · layer · impact · collapse"]
    M --> F["buildSankeyFlow<br/>seed outputs = Score"]
    F --> B["back-to-front flow split<br/>throughput ∝ contribution"]
    B --> R{"per-layer rank fold<br/>keep top-K, rest → other"}
    R --> V["SVG bands<br/>width ∝ contribution to Score"]
    R --> O["other node keeps foldedNodes"]
    O --> K["rankFoldedTail<br/>weakest first · dead flagged"]
    K --> P["pageFoldedTail → one page<br/>docs/sankey/fold_panel.js"]
```

---

## 🕸️ Layered DAG view (`/dag/`)

`docs/dag/` renders the aggregated model above as a left-to-right diagram —
observation families on the left, hidden layers in topological order, the output
on the right. It ships **alongside** the 3D starfield (`/graph/`), which is
unchanged; reach it from the Trace explorer's ⋯ menu.

```mermaid
flowchart LR
    S[snapshot] --> A["buildAggregatedGraphModel<br/>shared/aggregated_graph_model.js"]
    A --> C["assignDagColumns<br/>families left · output right"]
    C --> F["fold weakest per column<br/>maxNodesPerColumn"]
    F --> G["computeDagLayout<br/>size · colour · link width"]
    G --> V["dagLayoutToSvgString → SVG"]
    T["extractTooltips<br/>shared/ui_helpers.js"] --> G
```

- **Impact encodings** — node radius and colour intensity scale with per-node
  impact; link width scales with the contribution the merged synapses carry.
  Both reuse `TOPO_MIN/MAX_NODE_R` and `TOPO_MIN/MAX_LINK_W` from
  `shared/topology_diagram.js`, and link colour reuses the diverging weight-sum
  map from `shared/colour_maps.js`.
- **Tooltips** — the same observation summaries as the trace explorer, from
  `extractTooltips` (Issue #521), rendered as SVG `<title>` text and expanded in
  the Details panel.
- **Readability at full scale** — each column draws its strongest nodes and
  folds the remainder into a single grey aggregate. Nothing is dropped silently:
  the summary line states how many neurons are dead, how many the model
  collapsed, and how many the view folded.
- **Detail** — the header control trades readability for completeness (Coarse 8
  rows / Fine 20 rows per column).

![Layered DAG view, desktop](docs/evidence/issue-525-dag-desktop.png)

![Layered DAG view, phone](docs/evidence/issue-525-dag-phone.png)

---

## 🎯 Top-impact subgraph view (`/subgraph/`)

`docs/subgraph/` is the third candidate. Instead of drawing the whole network it
extracts only the **highest-contributing paths to the Score** and states how
much of the network that leaves out. On the default snapshot the default
settings draw 12 paths — 25 nodes and 24 links out of 4,120 neurons.

```mermaid
flowchart LR
    S[snapshot] --> A["buildAggregatedGraphModel<br/>families · layers · impact"]
    S --> W["computeTopContributingInputs<br/>squash-aware upstream walk"]
    A --> R["buildSubgraphSource<br/>ranked paths, once per snapshot"]
    W --> R
    R --> E["extractTopImpactSubgraph<br/>top N · min share"]
    E --> G["computeDagLayout → SVG<br/>shared/dag_layout.js"]
    E --> D["dead-zone summary<br/>excluded = total − subgraph"]
```

- **Extraction** — `computeTopContributingInputs` (`shared/graph_analysis.js`)
  ranks every observation by its squash-aware contribution to the output; the
  view keeps the top N that clear the minimum share and carves the matching
  nodes and edges out of the aggregated model.
- **Ranking cost (Issue #559)** — the `exhaustive` ranking is a **memoised DAG
  propagation**, not path enumeration. An observation's contribution is the sum
  over every path to the output of the product of per-hop shares; that value is
  computed once per node and reused, so the walk is linear/near-linear in
  synapses. On the published snapshot (4 120 neurons / 21 443 synapses) this
  drops the post-download `buildSubgraphSource` from tens of seconds to well
  under a second, and — unlike the old capped walk — the ranking is now complete
  rather than `truncated`. Back-edges are skipped, so recurrent networks still
  terminate. The one-off benchmark harness has been retired; the recorded
  measurements remain in
  [the original benchmark report](docs/archive/pr-summaries/pr-summary-559.md).

```mermaid
flowchart LR
    F["focus (output)"] --> D["DFS upstream<br/>skip back-edges → DAG"]
    D --> T["topological sweep<br/>totalMass = Σ Π share"]
    T --> M["memoise per node<br/>(computed once, reused)"]
    M --> R["rank inputs by mass<br/>+ best (max-product) path"]
```

- **Off the main thread (Issue #560)** — the whole heavy pipeline (**download →
  gunzip → parse → rank**) runs in a Web Worker (`subgraph/subgraph_worker.js`,
  driven by `shared/subgraph_worker_client.js` over the DOM-free
  `shared/subgraph_derivation.js`), so the page stays interactive on a phone
  while a 15.9 MB gzipped snapshot loads. Each phase advances the progress bar
  **honestly** — no indefinite frozen "Loading…" — and a worker failure surfaces
  loudly instead of hanging the spinner. Only the cheap
  `extractTopImpactSubgraph` (re-run on every control change) stays on the main
  thread. Browsers without module-Worker support fall back to the same pipeline
  on the main thread.

```mermaid
sequenceDiagram
    participant Page as subgraph.js (main thread)
    participant Worker as subgraph_worker.js
    Page->>Worker: postMessage(url / file)
    Worker-->>Page: phase "download" + byte progress
    Worker-->>Page: phase "gunzip"
    Worker-->>Page: phase "parse"
    Worker-->>Page: phase "rank" (buildSubgraphSource)
    Worker-->>Page: done { source, labels, descriptions }
    Note over Page: extractTopImpactSubgraph → render (cheap)
```

- **On-device cache (Issue #561)** — the derived result (parsed + ranked source,
  off the critical path) is cached in **IndexedDB** keyed by snapshot identity +
  a content signal (URL ⇒ HEAD `ETag`/`Last-Modified`, upload ⇒ file size +
  mtime), so a repeat visit for the **same** snapshot skips download → gunzip →
  parse → rank and reaches interactive nearly instantly. Invalidation is
  signal-driven — a changed snapshot yields a fresh derivation, never a stale
  subgraph — and the cache **fails open**: a miss, an eviction, a corrupted
  entry, no IndexedDB, or an unavailable signal falls straight through to the
  normal load with no error. Logic lives in the DOM-free
  `shared/subgraph_cache.js`.

```mermaid
flowchart LR
    V["repeat visit"] --> K["key = identity + signal"]
    K --> H{"fresh cache<br/>entry?"}
    H -- "hit" --> F["render (no download)"]
    H -- "miss / stale / fault" --> D["derive (worker)"]
    D --> C["cache result"] --> F
```

- **Controls** — **Top paths** (5–50) and **Min share** (0–5%) re-extract from
  the cached ranking, so changing either is instant.
- **Rendering** — the same layered layout, impact encodings and Issue #521
  observation tooltips as the DAG view, so the two candidates read alike.
- **Dead zones** — every observation, neuron and aggregate node excluded from
  the subgraph is counted in the Dead zones panel, alongside the neurons with no
  path to the Score at all. Excluded is always exactly total minus subgraph.
- **Troubleshooting** — picking a path (or tapping a node) shows the observation
  summary, the share of the Score it carries, and the full neuron chain.

![Top-impact subgraph view, desktop](docs/evidence/issue-527-subgraph-desktop.png)

![Top-impact subgraph view, phone](docs/evidence/issue-527-subgraph-phone.png)

The default snapshot ranked and rendered on a phone viewport, with the
derivation dispatched to the Web Worker (Issue #560):

![Top-impact subgraph on a phone, derived off the main thread](docs/evidence/issue-560-subgraph-phone.png)

---

## 🔀 Compare graph views (`/compare/`)

`docs/compare/` is the shared entry point for the three candidate replacement
views above. It loads no snapshot itself: it takes **one** snapshot URL and
wires every candidate to it as a launcher card, so the three are judged on
identical data (Issue #528, parent #522). The side-by-side `<iframe>` layout was
removed as too heavy on phones (Issue #554); the launcher cards remain.

- **Entry point**: `docs/compare/index.html`. Reach it from the **Compare graph
  views** button on the Trace explorer's overview, or by navigating to
  `/compare/` directly.
- **One snapshot, three views** — the header's snapshot URL field seeds every
  card. **Apply** re-points all three at the URL you typed; leaving it blank
  opens each view on its own default snapshot. The URL travels through the
  shared `snapshotUrl` query contract, and dangerous URL schemes are refused
  before they reach a link.
- **Cards** — one per candidate (**Layered DAG** `/dag/`, **Sankey contribution
  flow** `/sankey/`, **Top-impact subgraph** `/subgraph/`), each stating its
  tagline and which of the three #522 goals it serves best. The candidate list
  and link-building live in the DOM-free `docs/shared/candidate_views.js`,
  unit-tested by `tests/browser/candidate_comparison_test.js`.
- **Evaluation** — the recorded comparison and recommended winner live in
  `docs/archive/candidate-view-evaluation-528.md`.

```mermaid
flowchart LR
    U["snapshot URL<br/>(field or ?snapshotUrl=)"] --> C["docs/compare/<br/>launcher cards"]
    C --> D["/dag/ — layered DAG"]
    C --> S["/sankey/ — contribution flow"]
    C --> G["/subgraph/ — top-impact paths"]
```

![Compare graph views, desktop](docs/evidence/issue-554-compare-desktop.png)

![Compare graph views, phone](docs/evidence/issue-554-compare-phone.png)

---

## 🧭 Direction terminology (to avoid confusion)

The NEAT network computation direction and the explorer navigation direction are
**opposite**:

```mermaid
graph LR
    subgraph computation["🧠 Network Computation Direction"]
        direction LR
        obs["Observations<br/>(Inputs)"]
        hidden["Hidden<br/>Neurons"]
        out["Output<br/>Neurons"]
        obs -->|"activation<br/>flows forward"| hidden
        hidden -->|"weighted<br/>signals"| out
    end

    subgraph navigation["🔍 Explorer Navigation Direction"]
        direction RL
        out2["Output<br/>Neurons"]
        hidden2["Hidden<br/>Neurons"]
        obs2["Observations<br/>(Inputs)"]
        out2 -->|"click to<br/>trace upstream"| hidden2
        hidden2 -->|"follow inbound<br/>synapses"| obs2
    end

    style computation fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    style navigation fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    style obs fill:#fff9c4,stroke:#f9a825,color:#f57f17
    style out fill:#c8e6c9,stroke:#388e3c,color:#1b5e20
    style obs2 fill:#fff9c4,stroke:#f9a825,color:#f57f17
    style out2 fill:#c8e6c9,stroke:#388e3c,color:#1b5e20
```

- **Inbound synapses (UI)**: synapses that flow from an upstream neuron into the
  currently selected neuron (i.e. arrows point _toward_ the current neuron)

---

## 📥 Snapshot Loading Flow

How snapshots reach the viewer through `snapshot_loader.js`:

```mermaid
graph TD
    subgraph sources["📥 Snapshot Sources"]
        file_picker["File Picker<br/>(local JSON)"]
        url_param["?snapshotUrl=<br/>or ?file="]
        b64_param["?snapshotUrlB64=<br/>(base64url encoded)"]
        default["No params<br/>(auto-load default)"]
    end

    file_picker -->|"blob: URL"| normalise
    url_param -->|"raw URL"| normalise
    b64_param -->|"decode base64url<br/>→ UTF-8 URL"| decode["decodeBase64UrlToUtf8"]
    decode --> security
    default -->|"DEFAULT_SNAPSHOT_URL<br/>from config.js"| normalise

    security["isDangerousUrlScheme?"]
    normalise["normaliseSnapshotUrl"]
    normalise --> security

    security -->|"❌ javascript: / data:"| blocked["Blocked<br/>(security)"]
    security -->|"✅ safe"| fetch_snap["fetch() snapshot"]

    fetch_snap --> gzip{"gzip<br/>compressed?"}
    gzip -->|"yes (.gz)"| decompress["DecompressionStream<br/>(client-side gunzip)"]
    gzip -->|"no"| parse["JSON.parse"]
    decompress --> parse

    parse --> normalise_creature["normaliseCreature"]
    normalise_creature --> viewer["🖥️ Explorer renders<br/>the snapshot"]

    style sources fill:#fff3e0,stroke:#e65100,color:#bf360c
    style blocked fill:#ffcdd2,stroke:#c62828,color:#b71c1c
    style viewer fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    style security fill:#fff9c4,stroke:#f9a825,color:#f57f17
```

---

## 📦 Snapshot JSON Format

The expected format matches the output of NEAT-AI-Discovery's
`export_visualisation_snapshot` function:

```mermaid
classDiagram
    class Snapshot {
        meta
        creature
        recording
        derived
        tooltips?
    }

    class Meta {
        exportedAt : string
        discoveryVersion : string
        parquetFile : string
    }

    class Creature {
        neurons : Neuron[]
        synapses : Synapse[]
        input : number
        output : number
    }

    class Neuron {
        uuid : string
        type : input | hidden | output
        squash : string
        bias : number
    }

    class Synapse {
        from : string
        to : string
        weight : number
    }

    class Recording {
        obsIndices : number[]
        neurons : NeuronRecording map
    }

    class NeuronRecording {
        activation : number[]
        value : number[]
        errors : number[][]
        stats : object
    }

    class Derived {
        impactsByNeuronUuid : number map
        synapses : DerivedSynapse map
        reconstructionChecks : object[]
    }

    class DerivedSynapse {
        fromUuid : string
        toUuid : string
        weight : number
        contribution : number[]
        stats : object
    }

    Snapshot --> Meta
    Snapshot --> Creature
    Snapshot --> Recording
    Snapshot --> Derived
    Creature --> "0..*" Neuron
    Creature --> "0..*" Synapse
    Recording --> "0..*" NeuronRecording
    Derived --> "0..*" DerivedSynapse
```

```json
{
  "meta": {
    "exportedAt": "20251218T...",
    "discoveryVersion": "0.2.10",
    "parquetFile": "/path/to/records.parquet"
  },
  "creature": {
    "neurons": ["..."],
    "synapses": ["..."],
    "input": 20,
    "output": 1
  },
  "recording": {
    "obsIndices": [0, 1, 2, "..."],
    "neurons": {
      "output-0": {
        "activation": ["..."],
        "value": ["..."],
        "errors": [["..."], "..."],
        "stats": { "...": "..." }
      }
    }
  },
  "derived": {
    "impactsByNeuronUuid": { "output-0": 1.0, "...": "..." },
    "synapses": {
      "hidden-0→output-0": {
        "fromUuid": "hidden-0",
        "toUuid": "output-0",
        "weight": 2.0,
        "contribution": ["..."],
        "stats": { "meanContribution": 1.5, "...": "..." }
      }
    },
    "reconstructionChecks": ["..."]
  }
}
```

---

## 🧪 Testing

Tests live in `tests/`. They are moving from [Deno](https://deno.com/) to Python
and to plain JavaScript in a pinned headless Chromium (#704); see
[CONTRIBUTING.md](CONTRIBUTING.md#-tests). Run them with:

```bash
quality/python_tests.sh
python3 scripts/browser_tests.py
deno test -A --reporter=dot
```

Or use the quality gate (format + lint + test):

```bash
./quality.sh
```

### Quality gate pipeline

```mermaid
graph LR
    start["./quality.sh"] --> fmt

    subgraph pipeline["Quality Gate Pipeline"]
        direction LR
        fmt["📐 quality/format.sh<br/>--check"]
        lint["🔍 quality/lint.sh"]
        test["🧪 deno test -A --reporter=dot"]
        fmt -->|"pass"| lint
        lint -->|"pass"| test
    end

    test -->|"all pass"| ok["✅ OK"]
    fmt -->|"fail"| fix_fmt["Fix formatting"]
    lint -->|"fail"| fix_lint["Fix lint issues"]
    test -->|"fail"| fix_test["Fix failing tests"]

    style pipeline fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    style ok fill:#c8e6c9,stroke:#388e3c,color:#1b5e20
    style fix_fmt fill:#ffcdd2,stroke:#c62828,color:#b71c1c
    style fix_lint fill:#ffcdd2,stroke:#c62828,color:#b71c1c
    style fix_test fill:#ffcdd2,stroke:#c62828,color:#b71c1c
```

### Required checks (branch protection)

The default branch (**Develop**) is protected by the `Develop` repository
ruleset, and `milestone/**` branches by the `Vibe Coder milestone branches`
ruleset. The live rulesets (repo **Settings → Rules**) are the only source of
truth; they change often as CI checks improve, so no copy is kept in the repo
(#678). At the time of writing the following status checks are **required** and
block merge when they fail or never report:

| Context                 | Workflow                                                                   | Develop | milestone |
| ----------------------- | -------------------------------------------------------------------------- | ------- | --------- |
| `Quality Gate`          | [`deno-quality.yml`](.github/workflows/deno-quality.yml)                   | ✅      | ✅        |
| `a11y`                  | [`a11y.yml`](.github/workflows/a11y.yml)                                   | ✅      | ✅        |
| `gitleaks`              | [`gitleaks.yml`](.github/workflows/gitleaks.yml)                           | ✅      | ✅        |
| `markdownlint`          | [`markdown-lint.yml`](.github/workflows/markdown-lint.yml)                 | ✅      | ✅        |
| `dependency-review`     | [`dependency-review.yml`](.github/workflows/dependency-review.yml)         | ✅      | ✅        |
| `dependency-quarantine` | [`dependency-quarantine.yml`](.github/workflows/dependency-quarantine.yml) | ✅      | ✅        |
| `semgrep`               | [`semgrep.yml`](.github/workflows/semgrep.yml)                             | ✅      | ✅        |
| `shellcheck`            | [`shellcheck.yml`](.github/workflows/shellcheck.yml)                       | ✅      | ✅        |
| `update-version`        | [`semver-bump.yml`](.github/workflows/semver-bump.yml)                     | ✅      | —         |

`Quality Gate` runs `quality/format.sh --check` (dprint, for everything but
TypeScript), `deno fmt --check` (TypeScript), `quality/lint.sh` (Biome, for
JavaScript), `deno lint` (TypeScript), `quality/link.sh` (esbuild, for imports
between the published scripts), `deno check` (TypeScript), the Python and
browser tests, and `deno test -A --reporter=dot` with coverage. A script that
does not link — for example, one with the duplicate top-level identifier fixed
in #201 — turns it red and disables the **Merge** button (#211).

Because a required workflow that GitHub skips never reports its check, a
workflow that produces a required context **must not** set a workflow-level
`paths:` or `paths-ignore:` filter — the PR would wait on "Expected" forever.
Any check may become required, so
`tests/workflow_pull_request_paths_filter_test.py` forbids a `paths:` or
`paths-ignore:` filter on every workflow's `pull_request` trigger; a workflow
that only needs to act on some files skips the work inside the job instead (as
`a11y.yml` does).

Run `./quality.sh` locally before pushing to land green on the first attempt.

### Code-owner review for privileged CI paths

Issue #361 added [`.github/CODEOWNERS`](.github/CODEOWNERS), which defines the
owners of the privileged CI paths (the `@stSoftwareAU/developers` team):

- `/.github/workflows/` — run with the repository's secrets and (for
  `deploy.yml`) an OIDC `id-token`.
- `/.github/actions/` — composite/local actions invoked by those workflows.

CODEOWNERS defines these owners, and `"require_code_owner_review"` is `true` in
the live `Develop` ruleset, so GitHub requires a code-owner review at merge.

### Unit tests vs benchmarks

- **Unit tests verify correctness** — import a module, call a function with
  known inputs, assert the result. They must not measure performance.
- **Benchmarks verify performance** — use `deno bench` or a dedicated script to
  measure execution time. Benchmarks are expected to be slow and must not run as
  part of the unit-test suite.
- Unit tests run in parallel, so any timing-based assertion is unreliable by
  design.

### "What" tests vs "how" tests

Write **"what" tests** — tests that exercise real behaviour:

```ts
import { myFunction } from "../module.js";
Deno.test("myFunction doubles positive numbers", () => {
  assertEquals(myFunction(3), 6);
});
```

Do **not** write **"how" tests** — tests that read source files as text and grep
for implementation patterns:

```ts
// BAD — breaks on any refactor and tests nothing useful
const src = await Deno.readTextFile("module.js");
assert(src.includes("Math.pow"));
```

> **⚠️ Note:** If you swap quicksort for mergesort, "what" tests still pass
> (correct results). "How" tests break even though behaviour is unchanged, or
> worse, they pass while the code is actually broken.

### What can be unit-tested

Only pure, DOM-free modules can be tested in Deno:

| Module                                  | Testable functions                                                                                                                        |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `docs/impact_attribution.js`            | `computeImpactBreakdownToOutputs`, `computeInboundSynapseImpactAllocation`                                                                |
| `docs/impact_diagnostics.js`            | `squashDerivative`, `computeGradientProxyImpact`, `summariseSeriesStats`, etc.                                                            |
| `docs/shared/config.js`                 | `DEFAULT_SNAPSHOT_URL`, `SNAPSHOT_FALLBACK_URLS`, `ALLOWED_SNAPSHOT_ORIGINS`                                                              |
| `docs/shared/graph_analysis.js`         | `buildGraphIndex`, `computeReachableToOutputs`, `computeTopContributingInputs`                                                            |
| `docs/shared/snapshot_loader.js`        | `normaliseSnapshotUrl`, `decodeBase64UrlToUtf8`, `isDangerousUrlScheme`, `normaliseCreature`                                              |
| `docs/shared/colour_maps.js`            | `hash32`, `u01ToSigned`, `u32ToU01`, `neuronColourRgb01`, `synapseWeightStrength01`, `synapseWeightColourRgb01`, `synapseWeightColourCss` |
| `docs/shared/creature_overview.js`      | `computeNeuronBreakdown`, `computeSynapseStats`, `computeNetworkDepth`, `computeActivationDistribution`, `computeLayerTopology`           |
| `docs/shared/transitions.js`            | `prefersReducedMotion`, `synapseStaggerDelay`, duration constants                                                                         |
| `docs/shared/touch_gestures.js`         | `classifyTouch`, `detectSwipeDirection`, `momentumStep`, `clampMomentum`, `pinchZoomToward`, `clampZoomDistance`                          |
| `docs/shared/sparkline.js`              | `computeSparklinePoints`, `computeErrorHistogram`, `squashBadge`, `flattenErrors`                                                         |
| `docs/shared/correlation.js`            | `pearsonCorrelation`, `sampleSeries`, `computeTopInputCorrelations`                                                                       |
| `docs/shared/discovery.js`              | `normaliseCandidate`, `extractDiscoveryCandidates`                                                                                        |
| `docs/shared/diagnostics_scan.js`       | `scan1d`, `scan2d`, `computeNonFiniteIssues`, `computeNotRecordedIssues`, `computeErrorConcentrationIssues`                               |
| `docs/shared/theme.js`                  | `normaliseThemeMode`, `cycleThemeMode`, `themeModeLabel`, `themeModeGlyph`                                                                |
| `docs/shared/panel_resize.js`           | `parsePanelSize`, `clampPanelSize`, `resolveInitialPanelSize`, `computeDragPanelSize`, `loadPanelSize`, `savePanelSize`, `clearPanelSize` |
| `docs/shared/ui_helpers.js`             | `escapeHtml`, `extractTooltips`, `buildObservationTooltip`                                                                                |
| `docs/shared/progress_ui.js`            | `createProgressUi` — the shared `setStatus` / `showProgress` / `updateProgress` / `hideProgress` widget controller (#597)                 |
| `docs/shared/tooltips_fallback.js`      | `needsFallbackTooltips`, `mergeTooltipMaps`, `fallbackTooltipsUrl`, `loadFallbackTooltips`                                                |
| `docs/shared/selection_attribution.js`  | `normaliseSelectionSquash`, `computeSelectionWinShares`                                                                                   |
| `docs/shared/observation_families.js`   | `normaliseFamilyKey`, `deriveObservationFamily`, `groupObservationsByFamily`                                                              |
| `docs/shared/aggregated_graph_model.js` | `assignNeuronLayers`, `buildAggregatedGraphModel`                                                                                         |
| `docs/shared/sankey_flow.js`            | `buildSankeyFlow`, `bandWidth`, `rankFoldedTail`, `pageFoldedTail`                                                                        |
| `docs/sankey/tooltip_panel.js`          | `clampTooltipPosition`, `anchorPoint`, `createTooltipController`, `attachTooltipTrigger`, `attachTooltipDismissers`                       |
| `docs/sankey/fold_panel.js`             | `formatSharePercent`, `summariseFoldedTail`, `createFoldPanelController`, `attachFoldTrigger`, `attachFoldPanelDismissers`                |
| `docs/shared/sankey_responsive.js`      | `sankeyLayoutForWidth`, `sankeyViewWidth`                                                                                                 |
| `docs/shared/sankey_layout.js`          | `computeSankeyGeometry`, `truncateLabel`                                                                                                  |
| `docs/shared/viewbox_zoom.js`           | `fitWindow`, `fitHeightWindow`, `clampWindow`, `zoomWindow`, `panWindow`, `contentPointAt`, `contentDelta`, `zoomOf`, `maxZoomFor`        |
| `docs/sankey/zoom_pan.js`               | `createZoomPanController`, `attachZoomControls`                                                                                           |

> **💡 Tip:** Browser-only code (DOM, WebGL, Service Worker) cannot be
> unit-tested in Deno — skip it rather than faking it with grep-based
> assertions.

---

## 🇦🇺 Australian English

Comments and documentation use Australian English spelling (e.g., "colour",
"behaviour", "organisation").

> **⚠️ Note:** CSS properties like `prefers-color-scheme` and JavaScript API
> names retain American English spelling as they are web standards.

---

## 🖼️ PWA asset generation (icons + screenshots)

Python draws the icons and the favicon, with the standard library only:

```bash
python3 scripts/render_icons.py
```

Another script takes the screenshots. It serves `docs/` on a local port and
opens the app in the same headless Chromium as the browser tests, which it
downloads the first time. The app loads the public example snapshot, so it needs
the network:

```bash
python3 scripts/capture_screenshots.py
```

Outputs:

- `docs/favicon.ico`
- `docs/icons/icon-<size>x<size>.png`
- `docs/icons/icon-source.png`
- `docs/screenshots/desktop-screenshot.png`
- `docs/screenshots/desktop-inbound-modal.png`
- `docs/screenshots/mobile-screenshot.png`
- `docs/screenshots/iphone-screenshot.png`
- `docs/screenshots/iphone-inbound-modal.png`
- `docs/screenshots/ipad-screenshot.png`
- `docs/screenshots/ipad-inbound-modal.png`
- `docs/screenshots/graph-desktop.png`
- `docs/screenshots/graph-desktop-focus.png`
- `docs/screenshots/graph-desktop-tilt.png`

Last updated: 25-May-2026

---

## 🔗 Related Repositories

The NEAT-AI project is split across seven public repositories. Each focuses on
one concern and composes with the others as shown below.

| Repository                                                             | Role                                                                                                              |
| ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| [NEAT-AI](https://github.com/stSoftwareAU/NEAT-AI)                     | Primary Deno/TypeScript neural-network engine (evolution, training, WASM activation).                             |
| [NEAT-AI-core](https://github.com/stSoftwareAU/NEAT-AI-core)           | Shared native Rust library (`neat-core`) with numerics, topology helpers, and the chunked `.bin` training stream. |
| [NEAT-AI-Discovery](https://github.com/stSoftwareAU/NEAT-AI-Discovery) | Rust discovery module invoked by NEAT-AI via Deno FFI to search architectures and hyper-parameters.               |
| [NEAT-AI-Snapshot](https://github.com/stSoftwareAU/NEAT-AI-Snapshot)   | Creature/genome snapshot format and fixtures produced by NEAT-AI and consumed by downstream tools.                |
| [NEAT-AI-scorer](https://github.com/stSoftwareAU/NEAT-AI-scorer)       | Production forward-only scoring application built on `neat-core` via a path dependency.                           |
| [NEAT-AI-Explore](https://github.com/stSoftwareAU/NEAT-AI-Explore)     | Visualiser for creatures that reads NEAT-AI-Snapshot data.                                                        |
| [NEAT-AI-Examples](https://github.com/stSoftwareAU/NEAT-AI-Examples)   | Worked examples and tutorials that depend on NEAT-AI.                                                             |

### Dependency graph

```mermaid
graph TD
    Core[NEAT-AI-core<br/>Rust shared lib]
    Main[NEAT-AI<br/>Deno/TypeScript engine]
    Discovery[NEAT-AI-Discovery<br/>Rust, via Deno FFI]
    Snapshot[NEAT-AI-Snapshot<br/>creature data]
    Scorer[NEAT-AI-scorer<br/>Rust scorer app]
    Explore[NEAT-AI-Explore<br/>visualiser]
    Examples[NEAT-AI-Examples<br/>tutorials]

    Main -->|Deno FFI| Discovery
    Main -->|produces| Snapshot
    Scorer -->|path dependency| Core
    Explore -->|reads| Snapshot
    Examples -->|depends on| Main
```

Explore only reads snapshots and never compacts, rewrites or exports a creature,
so it has no NEAT-AI-core dependency and the family-wide compaction migration
(NEAT-AI-core#775) leaves it unchanged. See
[`docs/archive/compaction-audit-680.md`](docs/archive/compaction-audit-680.md)
for the audit.

---

## 📄 Licence

Apache Licence 2.0
