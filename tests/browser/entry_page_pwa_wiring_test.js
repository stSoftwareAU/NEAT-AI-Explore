import { test } from "./harness.js";
import { assertEquals } from "./test_helpers.js";
import { loadText } from "./dom_helpers.js";
import { loadServiceWorker } from "./pwa_sw_harness.js";

/**
 * Issue #549: every entry page under docs/ must be wired into the PWA
 * plumbing — Service Worker navigation routing, the STATIC_FILES precache
 * list, and the build-ID inject list.
 *
 * PR #548 added docs/compare/ and docs/sankey/ without any of the three, so
 * /compare/ was served the root Explorer shell (whose relative asset URLs then
 * 404) and the literal `__BUILD_ID__` placeholder shipped to production.
 *
 * This file checks the routing. `tests/entry_page_pwa_wiring_test.py` checks the
 * other two, and that entry_pages.json lists every entry page there is, so a
 * page added in future without PWA wiring fails instead of deploying green.
 */

test("SW navigation routes every docs/ entry page to its own shell (#549)", async () => {
  const sw = loadServiceWorker(await loadText("/docs/sw.js"));
  const pages = JSON.parse(await loadText("/tests/browser/entry_pages.json"));

  // "" is the root page, docs/index.html.
  for (const page of ["", ...pages]) {
    const folder = page === "" ? "" : `${page}/`;
    assertEquals(
      await sw.resolveNavigation(`/${folder}`),
      `./${folder}index.html`,
      `navigating to /${folder} must serve its own shell — add it to the ` +
        `navigation shell map in docs/sw.js, or the root Explorer shell is ` +
        `served and its relative asset URLs 404`,
    );
  }
});
