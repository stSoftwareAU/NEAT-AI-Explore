/**
 * Tests for Issue #424: each app-shell page must declare a distinct,
 * descriptive <title>.
 *
 * The <title> appears in the browser tab, history, and bookmarks, and is the
 * first thing a screen reader announces on page load. Two pages sharing one
 * title makes them indistinguishable in those lists. The Starfield page
 * previously reused the Graph page's title ("NEAT-AI Explore - Graph view");
 * these tests pin a unique title per page so the regression cannot return.
 */

import { test } from "./harness.js";
import { assert, assertEquals } from "./test_helpers.js";
import { loadText } from "./dom_helpers.js";

/** The three published app-shell pages and their expected document titles. */
const PAGES = [
  { path: "/docs/index.html", title: "NEAT-AI Explore" },
  {
    path: "/docs/graph/index.html",
    title: "NEAT-AI Explore - Graph view",
  },
  {
    path: "/docs/starfield/index.html",
    title: "NEAT-AI Explore - Starfield view",
  },
  {
    path: "/docs/subgraph/index.html",
    title: "NEAT-AI Explore - Top-impact subgraph view",
  },
];

/** Extract the trimmed text content of the first <title> element. */
function extractTitle(html) {
  const match = /<title>([\s\S]*?)<\/title>/i.exec(html);
  return match ? match[1].trim() : null;
}

for (const { path, title } of PAGES) {
  const shortName = path.split("/docs/").pop();

  test(`${shortName} declares the expected <title>`, async () => {
    const html = await loadText(path);
    assertEquals(
      extractTitle(html),
      title,
      `${shortName} must have <title>${title}</title>`,
    );
  });
}

test("app-shell pages have distinct titles", async () => {
  const titles = new Set();
  for (const { path } of PAGES) {
    const html = await loadText(path);
    const title = extractTitle(html);
    assert(title !== null, `${path} is missing a <title>`);
    assert(
      !titles.has(title),
      `Duplicate <title> "${title}" — each page must be uniquely identifiable`,
    );
    titles.add(title);
  }
  assertEquals(titles.size, PAGES.length);
});
