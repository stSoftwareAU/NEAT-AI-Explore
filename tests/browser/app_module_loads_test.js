/**
 * Regression test for Issue #200 — "app completely broken, can't fetch model".
 *
 * The browser's module loader rejects an ES module that declares the same
 * imported identifier twice (e.g. importing `formatTraceScore` from two
 * different paths). When that happens to `docs/app.js`, the whole PWA fails
 * to boot, the default snapshot is never fetched, and the user sees the
 * status stuck on "Loading…" — exactly the symptom reported in #200.
 *
 * Each entry module is loaded in an empty page. It may well stop there, because
 * the elements it works on are missing. What it must not do is fail to load:
 * itself or anything it imports missing, malformed or without a name that is
 * imported from it.
 */

import { test } from "./harness.js";
import { openFrame } from "./frame_helpers.js";

/** Whether `error` says that a module was missing, malformed or didn't link. */
function isLoadFailure(error) {
  return error?.name === "SyntaxError" ||
    /dynamically imported module/.test(error?.message);
}

/** Nothing on it, and nothing loaded from it goes to the network for data. */
const EMPTY_PAGE = `<!DOCTYPE html>
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'">`;

// Entry modules whose parse/link failure would leave the page stuck on
// "Loading…" in the browser. docs/dag/dag.js was added with Issue #525.
const ENTRY_MODULES = [
  "/docs/app.js",
  "/docs/dag/dag.js",
  "/docs/subgraph/subgraph.js",
  // Off-main-thread derivation worker (Issue #560): a broken worker script URL
  // or import failure would leave the subgraph page unable to derive.
  "/docs/subgraph/subgraph_worker.js",
];

for (const path of ENTRY_MODULES) {
  test(`${path} and everything it imports loads (Issue #200)`, async () => {
    const page = await openFrame(EMPTY_PAGE);
    try {
      await page.importModule(path);
    } catch (error) {
      if (isLoadFailure(error)) {
        throw new Error(`${path} failed to load: ${error.message}`);
      }
    } finally {
      page.close();
    }
  });
}
