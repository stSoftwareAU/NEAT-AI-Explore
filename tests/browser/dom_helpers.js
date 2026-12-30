/**
 * The published files, for tests that check their markup or data.
 *
 * Querying a parsed document pins what a user gets, not the source text, so
 * reordered attributes or changed whitespace never fail a test (#312).
 */

/** Parses an HTML string into a document. Its scripts do not run. */
export function parseHtml(html) {
  return new DOMParser().parseFromString(html, "text/html");
}

/** Fetches a file from the runner's server, for example `/docs/tooltips.json`. */
export async function loadText(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return await response.text();
}

/** Fetches and parses a page, for example `/docs/sankey/index.html`. */
export async function loadDocument(path) {
  return parseHtml(await loadText(path));
}

/** Fetches and parses the published `docs/index.html`. */
export function loadIndexDocument() {
  return loadDocument("/docs/index.html");
}
