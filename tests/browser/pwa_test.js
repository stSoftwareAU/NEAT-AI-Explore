import { test } from "./harness.js";
import { assert, assertEquals } from "./test_helpers.js";
import { loadText } from "./dom_helpers.js";
import { loadServiceWorker, parseStaticFiles } from "./pwa_sw_harness.js";

/** Fails unless the file at `path`, from the repository's root, is there. */
async function assertServed(path) {
  const response = await fetch(path, { method: "HEAD" });
  assert(response.ok, `${path}: HTTP ${response.status}`);
}

test("version.json exists and is SemVer X.Y.Z", async () => {
  const versionPath = "/version.json";
  const obj = JSON.parse(await loadText(versionPath));
  const v = obj?.version;
  assert(
    typeof v === "string",
    "Expected version.json to have a string 'version'",
  );
  assert(
    /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.test(v),
    "Expected version.json version to be SemVer X.Y.Z",
  );
});

test("docs PWA files exist", async () => {
  const paths = [
    "/docs/manifest.webmanifest",
    "/docs/sw.js",
    "/docs/index.html",
    "/docs/impact_attribution.js",
    "/docs/favicon.ico",
    "/docs/graph/index.html",
    "/docs/graph/graph.js",
    "/docs/graph/graph.css",
    "/docs/shared/snapshot_loader.js",
    "/docs/shared/theme.js",
    "/docs/shared/colour_maps.js",
    "/docs/starfield/index.html",
    "/docs/starfield/starfield.js",
    "/docs/starfield/starfield.css",
    // Boot scripts extracted from inline <script> blocks for the CSP in #218.
    "/docs/boot.js",
    "/docs/graph/boot.js",
    "/docs/starfield/boot.js",
    "/docs/dag/index.html",
    "/docs/dag/dag.js",
    "/docs/dag/dag.css",
    "/docs/dag/boot.js",
    "/docs/subgraph/index.html",
    "/docs/subgraph/subgraph.js",
    "/docs/subgraph/subgraph.css",
    "/docs/subgraph/boot.js",
  ];
  for (const path of paths) await assertServed(path);
});

test("manifest icons and screenshots exist on disk", async () => {
  const manifestPath = "/docs/manifest.webmanifest";
  const manifest = JSON.parse(await loadText(manifestPath));

  assert(Array.isArray(manifest.icons), "manifest.icons should be an array");
  assert(
    Array.isArray(manifest.screenshots),
    "manifest.screenshots should be an array",
  );

  for (const icon of manifest.icons) {
    assert(typeof icon.src === "string");
    await assertServed(`/docs/${icon.src}`);
  }

  for (const shot of manifest.screenshots) {
    assert(typeof shot.src === "string");
    await assertServed(`/docs/${shot.src}`);
  }
});

test("sw.js STATIC_FILES precaches starfield assets", async () => {
  // Parse the STATIC_FILES array structurally and assert it contains the
  // resolved starfield paths. This survives reordering, quote-style changes,
  // and the `?v=${VERSION}` cache-busting suffix — unlike a raw source grep.
  const swSource = await loadText("/docs/sw.js");
  const staticFiles = parseStaticFiles(swSource);
  const starfieldFiles = [
    "./starfield/index.html",
    "./starfield/starfield.js",
    "./starfield/starfield.css",
  ];
  for (const file of starfieldFiles) {
    assert(
      staticFiles.includes(file),
      `sw.js STATIC_FILES should precache ${file}`,
    );
  }
});

test("sw.js navigation handler routes each entry point to its app shell", async () => {
  // Drive the Service Worker's fetch handler with fake navigation requests and
  // assert the shell it actually serves — proving the starfield/graph routing
  // exists and works, rather than that the word "starfield" appears somewhere.
  const swSource = await loadText("/docs/sw.js");
  const sw = loadServiceWorker(swSource);

  assertEquals(
    await sw.resolveNavigation("/starfield/"),
    "./starfield/index.html",
    "navigating under /starfield/ should serve the starfield shell",
  );
  assertEquals(
    await sw.resolveNavigation("/dag/"),
    "./dag/index.html",
    "navigating under /dag/ should serve the layered DAG shell",
  );
  assertEquals(
    await sw.resolveNavigation("/subgraph/"),
    "./subgraph/index.html",
    "navigating under /subgraph/ should serve the top-impact subgraph shell",
  );
  assertEquals(
    await sw.resolveNavigation("/graph/"),
    "./graph/index.html",
    "navigating under /graph/ should serve the graph shell",
  );
  assertEquals(
    await sw.resolveNavigation("/"),
    "./index.html",
    "navigating to the root should serve the explorer shell",
  );
});

test("sw.js STATIC_FILES precaches the per-page boot.js scripts (#218)", async () => {
  // CSP `script-src 'self'` requires the boot scripts to be fetched, never
  // inlined. They must therefore be precached so the PWA still boots offline.
  // Parse STATIC_FILES so the `?v=${VERSION}` suffix is normalised away.
  const swSource = await loadText("/docs/sw.js");
  const staticFiles = parseStaticFiles(swSource);
  const bootFiles = [
    "./boot.js",
    "./graph/boot.js",
    "./starfield/boot.js",
    "./dag/boot.js",
    "./subgraph/boot.js",
  ];
  for (const file of bootFiles) {
    assert(
      staticFiles.includes(file),
      `sw.js STATIC_FILES should precache ${file}`,
    );
  }
});

test("manifest icons use single-purpose values", async () => {
  const manifestPath = "/docs/manifest.webmanifest";
  const manifest = JSON.parse(await loadText(manifestPath));
  for (const icon of manifest.icons) {
    const purpose = icon.purpose ?? "any";
    // Each icon entry should have exactly one purpose value
    assert(
      !purpose.includes(" "),
      `Icon ${icon.src} should have a single purpose value, got "${purpose}"`,
    );
    assert(
      purpose === "any" || purpose === "maskable",
      `Icon ${icon.src} purpose should be "any" or "maskable", got "${purpose}"`,
    );
  }
});
