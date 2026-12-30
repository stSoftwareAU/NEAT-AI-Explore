/**
 * Issue #228 — Regression guard for `deno.lock` after the Python Playwright
 * port-out (#222 series).
 *
 * Once all four Python scripts were ported to Deno (#224–#227) the lockfile
 * was refreshed so the only remaining `npm:playwright*` specifier matches the
 * single pinned import in `deno.json`. This test pins that contract so a stray
 * orphan entry (e.g. `npm:playwright@*` or `npm:@playwright/test@*`) cannot
 * regress in.
 *
 * `tests/python_dependencies_test.py` keeps Python packages out.
 */

import { assert, assertEquals } from "./test_helpers.ts";

const REPO_ROOT = new URL("..", import.meta.url);

interface DenoLock {
  specifiers?: Record<string, string>;
}

async function loadLock(): Promise<DenoLock> {
  const text = await Deno.readTextFile(new URL("deno.lock", REPO_ROOT));
  return JSON.parse(text) as DenoLock;
}

Deno.test("deno.lock has no orphan playwright specifiers", async () => {
  const lock = await loadLock();
  const specifiers = lock.specifiers ?? {};
  const playwrightKeys = Object.keys(specifiers).filter((k) =>
    k.startsWith("npm:playwright") || k.startsWith("npm:@playwright")
  );

  // After the port-out only the single pinned entry from deno.json's imports
  // map should survive a `deno cache --reload`.
  assertEquals(
    playwrightKeys.length,
    1,
    `expected exactly one npm:playwright* specifier in deno.lock, found:\n${
      playwrightKeys.join("\n")
    }`,
  );

  const [only] = playwrightKeys;
  assert(
    /^npm:playwright@\d+\.\d+\.\d+$/.test(only),
    `the lone playwright specifier must be a concrete X.Y.Z pin, got '${only}'`,
  );
  assert(
    !only.includes("@*"),
    `wildcard playwright specifier leaked back into deno.lock: '${only}'`,
  );
});

Deno.test("deno.lock playwright specifier matches the deno.json pin", async () => {
  const [lock, denoJsonText] = await Promise.all([
    loadLock(),
    Deno.readTextFile(new URL("deno.json", REPO_ROOT)),
  ]);
  const denoJson = JSON.parse(denoJsonText) as {
    imports?: Record<string, string>;
  };
  const pin = denoJson.imports?.["playwright"] ?? "";
  assert(pin.startsWith("npm:playwright@"), "deno.json must pin playwright");

  const lockKey = pin; // both use the `npm:playwright@X.Y.Z` form
  const specifiers = lock.specifiers ?? {};
  assert(
    Object.prototype.hasOwnProperty.call(specifiers, lockKey),
    `deno.lock missing the pinned specifier '${lockKey}' (specifiers: ${
      Object.keys(specifiers).join(", ")
    })`,
  );
  assertEquals(
    specifiers[lockKey],
    pin.slice("npm:playwright@".length),
    `lockfile resolution for '${lockKey}' should equal the deno.json pin`,
  );
});

Deno.test("deno.json pins playwright to an exact npm version", async () => {
  const text = await Deno.readTextFile(
    new URL("../deno.json", import.meta.url),
  );
  const config = JSON.parse(text) as { imports?: Record<string, string> };
  const spec = config.imports?.["playwright"];
  assert(
    typeof spec === "string" && spec.length > 0,
    "deno.json imports must define 'playwright'",
  );
  assert(
    spec!.startsWith("npm:playwright@"),
    `expected playwright to be an npm: specifier, got '${spec}'`,
  );
  // Forbid wildcards / ranges — the quarantine gate needs a concrete pin.
  assert(
    /^npm:playwright@\d+\.\d+\.\d+$/.test(spec!),
    `playwright must be pinned to an exact X.Y.Z version, got '${spec}'`,
  );
});
