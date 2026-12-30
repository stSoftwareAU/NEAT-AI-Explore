/**
 * Behavioural tests for `initThemeMode` (Issue #374).
 *
 * `initThemeMode` wires the theme toggle button(s) to the document: it resolves
 * the toggle ids, gates persistence on localStorage availability, applies the
 * saved mode on init, refreshes each button's glyph / title / aria-label, cycles
 * the theme on click, and keeps Auto mode in sync with OS `prefers-color-scheme`
 * changes. Its pure helpers are covered by `theme_test.js`; this file covers the
 * stateful DOM wiring that was previously only exercised incidentally by the
 * `docs/app.js` smoke test (which tolerates runtime errors).
 *
 * Each test runs `initThemeMode` in a page of its own, with a stand-in for
 * `localStorage` and for `matchMedia`, then asserts on observable DOM/state —
 * never on which private helper ran (Issue #312).
 */

import { test } from "./harness.js";
import { openFrame } from "./frame_helpers.js";
import { assertEquals } from "./test_helpers.js";
import { themeModeGlyph, themeModeLabel } from "../../docs/shared/theme.js";

// Theme colours mirrored from docs/shared/theme.js so assertions read clearly.
const COLOUR_LIGHT = "#f5f7fb";
const COLOUR_DARK = "#0a0e1a";

/** In-memory localStorage stand-in (persists within a single test). */
class MemoryStorage {
  store = new Map();
  getItem(key) {
    return this.store.has(key) ? (this.store.get(key) ?? null) : null;
  }
  setItem(key, value) {
    this.store.set(key, value);
  }
  removeItem(key) {
    this.store.delete(key);
  }
}

/** localStorage stand-in that throws on every access (private mode). */
class ThrowingStorage {
  getItem(_key) {
    throw new Error("storage blocked (private mode)");
  }
  setItem(_key, _value) {
    throw new Error("storage blocked (private mode)");
  }
  removeItem(_key) {
    throw new Error("storage blocked (private mode)");
  }
}

/** Minimal controllable MediaQueryList mock so tests can fire OS theme changes. */
class FakeMediaQueryList {
  matches;
  listeners = [];
  constructor(matches) {
    this.matches = matches;
  }
  addEventListener(_type, cb) {
    this.listeners.push(cb);
  }
  removeEventListener(_type, cb) {
    this.listeners = this.listeners.filter((l) => l !== cb);
  }
  /** Update the system preference and notify subscribers. */
  emitChange(matches) {
    this.matches = matches;
    for (const cb of this.listeners) cb();
  }
}

/**
 * Opens a page holding `buttonsHtml`, with `storage` as its localStorage and an
 * OS that prefers dark if `systemDark`.
 */
async function openThemePage(buttonsHtml, storage, systemDark = false) {
  const page = await openFrame(
    `<!DOCTYPE html><html><head>` +
      `<meta name="theme-color" content="#000000">` +
      `</head><body>${buttonsHtml}</body></html>`,
  );
  const mql = new FakeMediaQueryList(systemDark);
  page.window.matchMedia = () => mql;
  Object.defineProperty(page.window, "localStorage", { value: storage });
  const { initThemeMode } = await page.importModule("/docs/shared/theme.js");
  return { doc: page.document, mql, initThemeMode, close: page.close };
}

/** Read the first theme-color meta's content. */
function metaColour(doc) {
  return doc.querySelector('meta[name="theme-color"]')?.getAttribute(
    "content",
  ) ??
    null;
}

// ── init applies saved mode and labels the button ───────────────────────────

test("initThemeMode applies the saved mode and labels the button", async () => {
  const storage = new MemoryStorage();
  storage.setItem("themeMode", "dark");
  const env = await openThemePage(
    `<button id="themeToggle"></button>`,
    storage,
  );
  try {
    env.initThemeMode();
    const btn = env.doc.getElementById("themeToggle");
    // Glyph, title and aria-label all reflect the resolved (saved) mode.
    assertEquals(btn.textContent, themeModeGlyph("dark"));
    const expectedTitle = `Theme: ${themeModeLabel("dark")} (tap to cycle)`;
    // `.title` is set as a property by initThemeMode (the observable value).
    assertEquals(btn.title, expectedTitle);
    assertEquals(btn.getAttribute("aria-label"), expectedTitle);
    // Saved dark mode is applied to the document root and theme-color meta.
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), "dark");
    assertEquals(metaColour(env.doc), COLOUR_DARK);
  } finally {
    env.close();
  }
});

// ── click cycles the theme ──────────────────────────────────────────────────

test("initThemeMode cycles the theme on click and updates the button", async () => {
  const storage = new MemoryStorage(); // empty → starts in auto
  const env = await openThemePage(
    `<button id="themeToggle"></button>`,
    storage,
    false,
  );
  try {
    env.initThemeMode();
    const btn = env.doc.getElementById("themeToggle");
    // Starts in auto.
    assertEquals(btn.textContent, themeModeGlyph("auto"));

    // auto → light.
    btn.dispatchEvent(new Event("click"));
    assertEquals(btn.textContent, themeModeGlyph("light"));
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), "light");
    assertEquals(metaColour(env.doc), COLOUR_LIGHT);
    assertEquals(
      btn.getAttribute("aria-label"),
      `Theme: ${themeModeLabel("light")} (tap to cycle)`,
    );

    // light → dark.
    btn.dispatchEvent(new Event("click"));
    assertEquals(btn.textContent, themeModeGlyph("dark"));
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), "dark");
    assertEquals(metaColour(env.doc), COLOUR_DARK);

    // dark → auto (data-theme attribute removed).
    btn.dispatchEvent(new Event("click"));
    assertEquals(btn.textContent, themeModeGlyph("auto"));
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), null);

    // Cycled mode is persisted back to storage.
    assertEquals(storage.getItem("themeMode"), "auto");
  } finally {
    env.close();
  }
});

// ── persistence gate: localStorage unavailable ──────────────────────────────

test("initThemeMode falls back to auto when localStorage is unavailable", async () => {
  const env = await openThemePage(
    `<button id="themeToggle"></button>`,
    new ThrowingStorage(),
    false,
  );
  try {
    // Must not throw even though every storage access throws.
    env.initThemeMode();
    const btn = env.doc.getElementById("themeToggle");
    assertEquals(btn.textContent, themeModeGlyph("auto"));
    assertEquals(
      btn.getAttribute("aria-label"),
      `Theme: ${themeModeLabel("auto")} (tap to cycle)`,
    );
    // Auto mode leaves the root unthemed (tracks the OS preference).
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), null);
  } finally {
    env.close();
  }
});

// ── no toggle buttons present → no-op, no throw ─────────────────────────────

test("initThemeMode is a no-op when no toggle button exists", async () => {
  const env = await openThemePage(
    `<div>no toggle here</div>`,
    new MemoryStorage(),
  );
  try {
    // Should bail out cleanly without touching the document root.
    env.initThemeMode();
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), null);
  } finally {
    env.close();
  }
});

// ── multiple toggle buttons are all wired ───────────────────────────────────

test("initThemeMode wires every configured toggle button", async () => {
  const storage = new MemoryStorage();
  const env = await openThemePage(
    `<button id="themeToggle"></button><button id="themeToggleAlt"></button>`,
    storage,
  );
  try {
    env.initThemeMode({ toggleButtonIds: ["themeToggle", "themeToggleAlt"] });
    const a = env.doc.getElementById("themeToggle");
    const b = env.doc.getElementById("themeToggleAlt");
    assertEquals(a.textContent, themeModeGlyph("auto"));
    assertEquals(b.textContent, themeModeGlyph("auto"));

    // A click on the second button cycles state and refreshes BOTH buttons.
    b.dispatchEvent(new Event("click"));
    assertEquals(a.textContent, themeModeGlyph("light"));
    assertEquals(b.textContent, themeModeGlyph("light"));
  } finally {
    env.close();
  }
});

// ── Auto mode tracks OS prefers-color-scheme changes ────────────────────────

test("initThemeMode keeps Auto mode in sync with OS theme changes", async () => {
  const storage = new MemoryStorage(); // empty → auto
  const env = await openThemePage(
    `<button id="themeToggle"></button>`,
    storage,
    false,
  );
  try {
    env.initThemeMode();
    // Auto + light OS → light colour.
    assertEquals(metaColour(env.doc), COLOUR_LIGHT);

    // OS flips to dark while in Auto → theme-color follows.
    env.mql.emitChange(true);
    assertEquals(metaColour(env.doc), COLOUR_DARK);
    // Auto leaves the document root unthemed regardless of OS preference.
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), null);
  } finally {
    env.close();
  }
});

// ── OS changes are ignored once an explicit mode is chosen ──────────────────

test("initThemeMode ignores OS changes when an explicit mode is set", async () => {
  const storage = new MemoryStorage();
  const env = await openThemePage(
    `<button id="themeToggle"></button>`,
    storage,
    false,
  );
  try {
    env.initThemeMode();
    const btn = env.doc.getElementById("themeToggle");
    // Cycle auto → light (explicit).
    btn.dispatchEvent(new Event("click"));
    assertEquals(metaColour(env.doc), COLOUR_LIGHT);

    // OS flips to dark, but explicit Light must not change.
    env.mql.emitChange(true);
    assertEquals(metaColour(env.doc), COLOUR_LIGHT);
    assertEquals(env.doc.documentElement.getAttribute("data-theme"), "light");
  } finally {
    env.close();
  }
});
