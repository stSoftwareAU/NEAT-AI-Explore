/**
 * Page parsing for tests that check the published markup.
 *
 * Querying a parsed document pins what a user gets, not the source text, so
 * reordered attributes or changed whitespace never fail a test (#312).
 */

/** Parses an HTML string into a document. Its scripts do not run. */
export function parseHtml(html) {
  return new DOMParser().parseFromString(html, "text/html");
}

/** Fetches a page from the runner's server, for example `/docs/index.html`. */
export async function loadDocument(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return parseHtml(await response.text());
}

/** Fetches and parses the published `docs/index.html`. */
export function loadIndexDocument() {
  return loadDocument("/docs/index.html");
}
