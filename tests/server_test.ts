/**
 * Behaviour tests for the local static server (`helpers/server.py`, #702).
 *
 * Each test starts the real server and speaks HTTP to it, covering content
 * types, containment within the served directory, the entry page fallback,
 * redirects, HEAD and start-up failure.
 */

import { extname, fromFileUrl, relative } from "@std/path";
import { assert, assertEquals } from "./test_helpers.ts";

const REPO_ROOT = fromFileUrl(new URL("..", import.meta.url));
const DOCS = `${REPO_ROOT}docs`;
const SERVER_SH = `${REPO_ROOT}helpers/server.sh`;
const SERVER_PY = `${REPO_ROOT}helpers/server.py`;
const READY_LINE = "Press Ctrl+C to stop";
const HTML = { accept: "text/html" };

function freePort(): number {
  const listener = Deno.listen({ port: 0 });
  const { port } = listener.addr as Deno.NetAddr;
  listener.close();
  return port;
}

/** Runs `command`, calls `fn` once the server is listening, then stops it. */
async function withProcess(
  command: Deno.Command,
  fn: () => Promise<void>,
): Promise<void> {
  const child = command.spawn();
  const reader = child.stdout.pipeThrough(new TextDecoderStream()).getReader();
  try {
    let out = "";
    while (!out.split("\n").includes(READY_LINE)) {
      const { value, done } = await reader.read();
      assert(!done, `server stopped before it was ready:\n${out}`);
      out += value;
    }
    await fn();
  } finally {
    try {
      child.kill();
    } catch {
      // Already exited.
    }
    await child.status;
    await reader.cancel();
  }
}

async function withServer(
  dir: string,
  fn: (port: number) => Promise<void>,
): Promise<void> {
  const port = freePort();
  const command = new Deno.Command("bash", {
    args: [SERVER_SH, String(port), dir],
    stdin: "null",
    stdout: "piped",
    stderr: "null",
  });
  await withProcess(command, () => fn(port));
}

async function get(port: number, path: string, init?: RequestInit) {
  const res = await fetch(`http://127.0.0.1:${port}${path}`, {
    redirect: "manual",
    ...init,
  });
  const body = new Uint8Array(await res.arrayBuffer());
  return {
    status: res.status,
    headers: res.headers,
    body,
    text: new TextDecoder().decode(body),
  };
}

/** Sends `target` verbatim, for paths that `fetch` would normalise. */
async function rawGet(
  port: number,
  target: string,
  headers: Record<string, string> = {},
) {
  const conn = await Deno.connect({ hostname: "127.0.0.1", port });
  const lines = Object.entries(headers).map(([k, v]) => `${k}: ${v}\r\n`);
  const request = `GET ${target} HTTP/1.0\r\n${lines.join("")}\r\n`;
  const writer = conn.writable.getWriter();
  await writer.write(new TextEncoder().encode(request));
  writer.releaseLock();
  const response = await new Response(conn.readable).text();
  const split = response.indexOf("\r\n\r\n");
  const head = response.slice(0, split);
  return {
    status: Number(head.split(" ")[1]),
    headers: head,
    body: response.slice(split + 4),
  };
}

async function extensionsUnder(dir: string): Promise<Set<string>> {
  const found = new Set<string>();
  for await (const entry of Deno.readDir(dir)) {
    if (entry.isDirectory) {
      const nested = await extensionsUnder(`${dir}/${entry.name}`);
      for (const ext of nested) found.add(ext);
    } else {
      found.add(extname(entry.name).toLowerCase());
    }
  }
  return found;
}

const EXPECTED_TYPES: Record<string, string> = {
  "index.html": "text/html; charset=UTF-8",
  "sw.js": "text/javascript; charset=UTF-8",
  "styles.css": "text/css; charset=UTF-8",
  "tooltips.json": "application/json; charset=UTF-8",
  "manifest.webmanifest": "application/manifest+json; charset=UTF-8",
  "favicon.ico": "image/vnd.microsoft.icon",
  "icons/icon-192x192.png": "image/png",
  "rust-build-cleanup-audit.md": "text/markdown; charset=UTF-8",
  "evidence/_issue_512_shot.ts": "video/mp2t",
};

Deno.test("server sends the right type and bytes for every docs/ type", async () => {
  await withServer("docs", async (port) => {
    for (const [file, type] of Object.entries(EXPECTED_TYPES)) {
      const res = await get(port, `/${file}`);
      assertEquals(res.status, 200, `${file}: status ${res.status}`);
      assertEquals(res.headers.get("content-type"), type, `${file}: type`);
      const disk = await Deno.readFile(`${DOCS}/${file}`);
      assertEquals(res.body.join(), disk.join(), `${file}: body differs`);
    }
  });
  const covered = new Set(Object.keys(EXPECTED_TYPES).map((f) => extname(f)));
  for (const ext of await extensionsUnder(DOCS)) {
    assert(covered.has(ext), `no content type expectation for '${ext}'`);
  }
});

Deno.test("server refuses paths outside the served directory", async () => {
  await withServer("docs", async (port) => {
    for (
      const target of [
        "/../deno.json",
        "/%2e%2e/deno.json",
        "/..%2fdeno.json",
        "/missing/../../deno.json",
        "/%5c..%5cdeno.json",
        "/index.html%00",
      ]
    ) {
      const res = await rawGet(port, target);
      assertEquals(res.status, 404, `${target}: status ${res.status}`);
      assert(!res.body.includes("minimumDependencyAge"), `${target} leaked`);
    }
    assertEquals((await rawGet(port, "/index.html")).status, 200);
  });
});

Deno.test("server hides dotfiles, listings and symlinks leading out", async () => {
  const tmp = await Deno.makeTempDir();
  try {
    const root = `${tmp}/root`;
    await Deno.mkdir(`${root}/sub`, { recursive: true });
    await Deno.mkdir(`${tmp}/outside`);
    await Deno.writeTextFile(`${root}/index.html`, "home");
    await Deno.writeTextFile(`${root}/page.txt`, "page");
    await Deno.writeTextFile(`${root}/.env`, "TOPSECRET");
    await Deno.writeTextFile(`${root}/sub/listed.txt`, "listed");
    await Deno.writeTextFile(`${tmp}/outside/secret.txt`, "TOPSECRET");
    await Deno.symlink("page.txt", `${root}/inside.txt`);
    await Deno.symlink("../outside", `${root}/out`);

    await withServer(relative(REPO_ROOT, root), async (port) => {
      const inside = await rawGet(port, "/inside.txt");
      assertEquals(inside.status, 200);
      assertEquals(inside.body, "page");
      for (
        const target of [
          "/out/secret.txt",
          "/missing/../out/secret.txt",
          "/.env",
          "/sub/",
        ]
      ) {
        const res = await rawGet(port, target);
        assertEquals(res.status, 404, `${target}: status ${res.status}`);
        assert(!res.body.includes("TOPSECRET"), `${target} leaked`);
        assert(!res.body.includes("listed.txt"), `${target} listed files`);
      }
    });
  } finally {
    await Deno.remove(tmp, { recursive: true });
  }
});

Deno.test("server falls back to the entry page for navigations only", async () => {
  const explorer = await Deno.readTextFile(`${DOCS}/index.html`);
  const graph = await Deno.readTextFile(`${DOCS}/graph/index.html`);
  await withServer("docs", async (port) => {
    for (
      const [path, body] of [
        ["/graph/nope", graph],
        ["/nope", explorer],
        ["/graphs", explorer],
      ]
    ) {
      const res = await get(port, path, { headers: HTML });
      assertEquals(res.status, 200, `${path}: status ${res.status}`);
      assertEquals(res.text, body, `${path}: wrong entry page`);
      const plain = await get(port, path);
      assertEquals(plain.status, 404, `${path} without Accept`);
      const head = await get(port, path, { method: "HEAD", headers: HTML });
      assertEquals(head.status, 404, `HEAD ${path}`);
    }
  });
});

Deno.test("server answers a missing path with a plain-text Not Found", async () => {
  await withServer("docs", async (port) => {
    for (const path of ["/nope", "/.env", "/evidence/", "/%zz"]) {
      for (const [method, body] of [["GET", "Not Found"], ["HEAD", ""]]) {
        const res = await get(port, path, { method });
        const label = `${method} ${path}`;
        assertEquals(res.status, 404, `${label}: status ${res.status}`);
        const type = res.headers.get("content-type");
        assertEquals(type, "text/plain;charset=UTF-8", `${label}: ${type}`);
        assertEquals(res.headers.get("content-length"), "9", label);
        assertEquals(res.text, body, `${label}: ${res.text}`);
      }
    }
  });
});

Deno.test("server redirects to the canonical path, never off-site", async () => {
  const graph = await Deno.readTextFile(`${DOCS}/graph/index.html`);
  await withServer("docs", async (port) => {
    const res = await get(port, "/graph?x=1");
    assertEquals(res.status, 301);
    assertEquals(res.headers.get("location"), "/graph/?x=1");
    assertEquals((await get(port, "/graph/")).text, graph);
    const doubled = await rawGet(port, "//graph");
    assert(!/^location:\s*\/\//im.test(doubled.headers), doubled.headers);
  });
});

Deno.test("server answers HEAD with the length and no body", async () => {
  const { size } = await Deno.stat(`${DOCS}/index.html`);
  await withServer("docs", async (port) => {
    const res = await get(port, "/index.html", { method: "HEAD" });
    assertEquals(res.status, 200);
    assertEquals(res.headers.get("content-length"), String(size));
    assertEquals(res.body.length, 0);
  });
});

Deno.test("server fails loud when the port is taken", async () => {
  const listener = Deno.listen({ hostname: "0.0.0.0", port: 0 });
  try {
    const { port } = listener.addr as Deno.NetAddr;
    const out = await new Deno.Command("python3", {
      args: [SERVER_PY, String(port)],
      stdin: "null",
    }).output();
    assert(!out.success, "server must exit non-zero");
    const stderr = new TextDecoder().decode(out.stderr);
    assert(/in use/i.test(stderr), stderr);
  } finally {
    listener.close();
  }
});

Deno.test("server takes the directory from SERVE_DIR", async () => {
  const tmp = await Deno.makeTempDir();
  try {
    await Deno.writeTextFile(`${tmp}/index.html`, "from SERVE_DIR");
    const port = freePort();
    const command = new Deno.Command("python3", {
      args: [SERVER_PY, String(port)],
      env: { SERVE_DIR: relative(REPO_ROOT, tmp) },
      stdin: "null",
      stdout: "piped",
      stderr: "null",
    });
    await withProcess(command, async () => {
      assertEquals((await get(port, "/index.html")).text, "from SERVE_DIR");
    });
  } finally {
    await Deno.remove(tmp, { recursive: true });
  }
});
