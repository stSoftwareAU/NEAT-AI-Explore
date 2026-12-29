import { test } from "./harness.js";
import { assert, assertEquals } from "./test_helpers.js";
import { loadDocument, loadIndexDocument, parseHtml } from "./dom_helpers.js";

test("parseHtml gives a document to query", () => {
  const page = parseHtml('<p class="b a">one</p><p>two</p>');
  assertEquals(page.querySelector("p.a").textContent, "one");
  assertEquals(page.querySelectorAll("p").length, 2);
});

test("loadIndexDocument gives the published page", async () => {
  const page = await loadIndexDocument();
  assert(page !== document, "a parsed copy, not the test's own page");
  assert(page.title.includes("NEAT-AI"), `unexpected title: ${page.title}`);
});

test("loadDocument fails for a page that is not there", async () => {
  let message = "nothing was thrown";
  try {
    await loadDocument("/docs/absent.html");
  } catch (error) {
    message = error.message;
  }
  assertEquals(message, "/docs/absent.html: HTTP 404");
});
