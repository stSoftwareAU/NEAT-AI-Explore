/**
 * Structural tests for the topology pop-out modal markup (Issue #241).
 *
 * The static HTML in `docs/index.html` must declare the modal scaffold so the
 * page renders the close button, title, backdrop, and body container without
 * any JS having run. The markup tests parse the HTML into a DOM and assert
 * the structural / accessibility contract via semantic queries, so attribute
 * reordering or class renames cannot flag a refactor as a regression
 * (Issue #312).
 */

import { test } from "./harness.js";
import { assert, assertEquals } from "./test_helpers.js";
import { loadDocument } from "./dom_helpers.js";

const HTML_PATH = "/docs/index.html";

test("index.html: declares the topology pop-out modal scaffold (Issue #241)", async () => {
  const doc = await loadDocument(HTML_PATH);
  const modal = doc.getElementById("topoModal");
  assert(modal, "missing #topoModal");
  assertEquals(
    modal.getAttribute("role"),
    "dialog",
    '#topoModal must declare role="dialog"',
  );
  assertEquals(
    modal.getAttribute("aria-modal"),
    "true",
    '#topoModal must declare aria-modal="true"',
  );
  assertEquals(
    modal.getAttribute("aria-labelledby"),
    "topoModalTitle",
    "#topoModal must label itself via #topoModalTitle",
  );
  assert(
    modal.hasAttribute("hidden"),
    "#topoModal must default to the hidden state",
  );
});

test("index.html: modal contains close button, title, body, and backdrop (Issue #241)", async () => {
  const doc = await loadDocument(HTML_PATH);
  const close = doc.querySelector(".topoModalClose");
  assert(close, "missing .topoModalClose button");
  assertEquals(
    close.getAttribute("aria-label"),
    "Close",
    "close button must expose an aria-label",
  );
  assert(doc.getElementById("topoModalTitle"), "missing #topoModalTitle h2");
  assert(doc.getElementById("topoModalBody"), "missing #topoModalBody slot");
  assert(
    doc.querySelector(".topoModalBackdrop"),
    "missing .topoModalBackdrop element",
  );
});
