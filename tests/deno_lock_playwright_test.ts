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
 * It also sweeps the repo for any reintroduced Python Playwright artefacts:
 * Python scripts under `scripts/` and `helpers/` that import anything outside
 * the standard library, `requirements*.txt`, and `pyproject.toml`. Issue #702
 * brought standard-library Python scripts back.
 *
 * Note (#331): a prose grep for `pip install ... playwright` instructions in
 * README/CONTRIBUTING was removed. A forbidden free-text pattern in docs is a
 * lint/CI policy concern, not a unit-test assertion — it broke on rewording
 * and gave little signal. The durable artefact checks (no third-party Python
 * imports, no Python project metadata) remain and cover the actual port-out
 * regression.
 */

import { basename, fromFileUrl } from "@std/path";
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

// Runs each script and reports `<file name>: <module it could not import>`, or
// `<file name>: ok`. -S keeps site-packages off the path, so third-party imports
// fail. run_path does not use `__main__`, so no script's CLI runs.
const IMPORT_REPORTER = `import os, runpy, sys
for path in sys.argv[1:]:
    try:
        runpy.run_path(path)
        result = "ok"
    except ModuleNotFoundError as error:
        result = error.name
    print(f"{os.path.basename(path)}: {result}")`;

async function importReport(paths: string[]): Promise<string> {
  const { stdout, stderr } = await new Deno.Command("python3", {
    args: ["-I", "-S", "-c", IMPORT_REPORTER, ...paths],
    stdin: "null",
  }).output();
  // Any other error ends the report early, so its traceback is included.
  return new TextDecoder().decode(stdout) + new TextDecoder().decode(stderr);
}

Deno.test("Python scripts import only the standard library (#702)", async () => {
  const paths: string[] = [];
  for (const dir of ["helpers/", "scripts/"]) {
    const url = new URL(dir, REPO_ROOT);
    for await (const entry of Deno.readDir(url)) {
      if (entry.isFile && entry.name.endsWith(".py")) {
        paths.push(fromFileUrl(new URL(entry.name, url)));
      }
    }
  }
  const names = paths.map((path) => basename(path));
  for (const name of ["server.py", "inject_build_id.py"]) {
    assert(names.includes(name), `${name} was not checked: ${names}`);
  }
  assertEquals(
    await importReport(paths),
    names.map((name) => `${name}: ok\n`).join(""),
  );
});

Deno.test("a Python script with a third-party import is refused", async () => {
  const dir = await Deno.makeTempDir();
  try {
    const thirdParty = `${dir}/third_party.py`;
    const standard = `${dir}/standard.py`;
    await Deno.writeTextFile(thirdParty, "import playwright\n");
    await Deno.writeTextFile(standard, "import json\n");
    assertEquals(
      await importReport([thirdParty, standard]),
      "third_party.py: playwright\nstandard.py: ok\n",
    );
  } finally {
    await Deno.remove(dir, { recursive: true });
  }
});

Deno.test("no Python project metadata files remain at repo root", async () => {
  const offenders: string[] = [];
  for await (const entry of Deno.readDir(REPO_ROOT)) {
    if (!entry.isFile) continue;
    if (
      entry.name === "pyproject.toml" ||
      /^requirements.*\.txt$/.test(entry.name)
    ) {
      offenders.push(entry.name);
    }
  }
  assertEquals(
    offenders.length,
    0,
    `expected no Python project metadata at repo root, found: ${
      offenders.join(", ")
    }`,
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
