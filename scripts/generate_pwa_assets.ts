/**
 * Capture the PWA screenshots of NEAT-AI Explore with npm:playwright.
 * `scripts/render_icons.py` draws the icons.
 *
 * Outputs:
 * - docs/screenshots/{desktop,mobile,iphone,ipad}-screenshot.png
 * - docs/screenshots/{desktop,iphone,ipad}-inbound-modal.png
 * - docs/screenshots/graph-{desktop,desktop-focus,desktop-tilt}.png
 *
 * Usage (from repo root):
 *   deno run -A --node-modules-dir=none scripts/generate_pwa_assets.ts
 */

import { chromium, type Page } from "playwright";
import { serveDir } from "@std/http/file-server";
import { fromFileUrl } from "@std/path";

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const REPO_ROOT = fromFileUrl(new URL("..", import.meta.url));
const DOCS_DIR = `${REPO_ROOT}docs`;
const SHOTS_DIR = `${DOCS_DIR}/screenshots`;

// Default snapshot consumed by the app — pinned so README screenshots stay
// stable even if the in-app default changes in future.
const SNAPSHOT_URL =
  "https://stsoftwareau.github.io/NEAT-AI-Snapshot/snapshot.json.gz";

// Wait until the app's #status element flips to ok or warn. Identical to the
// Python original so success criteria stay aligned.
const STATUS_READY_PREDICATE = `(() => {
  const el = document.getElementById('status');
  if (!el) return false;
  return el.classList.contains('ok') || el.classList.contains('warn');
})()`;

// ---------------------------------------------------------------------------
// Screenshot capture — Playwright against a local docs/ file-server.
// ---------------------------------------------------------------------------

interface ServerHandle {
  url: string;
  shutdown: () => Promise<void>;
}

function startDocsServer(): ServerHandle {
  // Bind to ephemeral port (0) so concurrent runs don't collide.
  const controller = new AbortController();
  const server = Deno.serve(
    {
      port: 0,
      hostname: "127.0.0.1",
      signal: controller.signal,
      onListen: () => {/* suppress default banner */},
    },
    (req) => serveDir(req, { fsRoot: DOCS_DIR, quiet: true }),
  );
  const addr = server.addr as Deno.NetAddr;
  return {
    url: `http://127.0.0.1:${addr.port}/`,
    shutdown: async () => {
      controller.abort();
      try {
        await server.finished;
      } catch (_) { /* aborted */ }
    },
  };
}

async function loadApp(
  page: Page,
  serverUrl: string,
  label: string,
): Promise<void> {
  const target = `${serverUrl}?snapshotUrl=${encodeURIComponent(SNAPSHOT_URL)}`;
  await page.goto(target, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(STATUS_READY_PREDICATE, undefined, {
    timeout: 180_000,
  });
  await page.waitForTimeout(250);
  try {
    const overflow = await page.evaluate(
      "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2",
    );
    if (overflow) {
      console.warn(`Warning: horizontal overflow detected in ${label}`);
    }
  } catch (_) { /* best-effort */ }
}

async function openInboundModal(page: Page): Promise<void> {
  await page.click(".impactBreakdownBtn");
  await page.waitForSelector("#pathModal.isOpen", { timeout: 10_000 });
  await page.waitForTimeout(150);
}

async function loadGraph(
  page: Page,
  serverUrl: string,
  label: string,
): Promise<void> {
  await page.goto(`${serverUrl}graph/`, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(STATUS_READY_PREDICATE, undefined, {
    timeout: 180_000,
  });
  await page.waitForTimeout(400);
  try {
    const overflow = await page.evaluate(
      "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2",
    );
    if (overflow) {
      console.warn(`Warning: horizontal overflow detected in ${label} (graph)`);
    }
  } catch (_) { /* best-effort */ }
}

async function captureScreenshots(): Promise<void> {
  await Deno.mkdir(SHOTS_DIR, { recursive: true });

  const server = startDocsServer();
  const browser = await chromium.launch();
  try {
    // Desktop (manifest + inbound modal variant)
    const desktopCtx = await browser.newContext({
      viewport: { width: 1280, height: 720 },
    });
    const desktopPage = await desktopCtx.newPage();
    await loadApp(desktopPage, server.url, "Desktop");
    await desktopPage.screenshot({
      path: `${SHOTS_DIR}/desktop-screenshot.png`,
      fullPage: true,
    });
    await openInboundModal(desktopPage);
    await desktopPage.screenshot({
      path: `${SHOTS_DIR}/desktop-inbound-modal.png`,
      fullPage: true,
    });
    await desktopCtx.close();

    // Mobile (manifest)
    const mobileCtx = await browser.newContext({
      viewport: { width: 720, height: 1280 },
      userAgent:
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    });
    const mobilePage = await mobileCtx.newPage();
    await loadApp(mobilePage, server.url, "Mobile");
    await mobilePage.screenshot({
      path: `${SHOTS_DIR}/mobile-screenshot.png`,
      fullPage: true,
    });
    await mobileCtx.close();

    // iPhone (README)
    const iphoneCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 3,
      isMobile: true,
      hasTouch: true,
      userAgent:
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    });
    const iphonePage = await iphoneCtx.newPage();
    await loadApp(iphonePage, server.url, "iPhone");
    await iphonePage.screenshot({
      path: `${SHOTS_DIR}/iphone-screenshot.png`,
      fullPage: true,
    });
    await openInboundModal(iphonePage);
    await iphonePage.screenshot({
      path: `${SHOTS_DIR}/iphone-inbound-modal.png`,
      fullPage: true,
    });
    await iphoneCtx.close();

    // iPad (README)
    const ipadCtx = await browser.newContext({
      viewport: { width: 820, height: 1180 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
      userAgent:
        "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    });
    const ipadPage = await ipadCtx.newPage();
    await loadApp(ipadPage, server.url, "iPad");
    await ipadPage.screenshot({
      path: `${SHOTS_DIR}/ipad-screenshot.png`,
      fullPage: true,
    });
    await openInboundModal(ipadPage);
    await ipadPage.screenshot({
      path: `${SHOTS_DIR}/ipad-inbound-modal.png`,
      fullPage: true,
    });
    await ipadCtx.close();

    // Graph (README) — three desktop shots.
    const graphCtx = await browser.newContext({
      viewport: { width: 1280, height: 720 },
    });
    const graphPage = await graphCtx.newPage();
    await loadGraph(graphPage, server.url, "Desktop (graph)");
    await graphPage.screenshot({
      path: `${SHOTS_DIR}/graph-desktop.png`,
      fullPage: true,
    });

    // Focus HUD — click centre to focus a neuron.
    try {
      await graphPage.mouse.click(640, 360);
      await graphPage.waitForTimeout(250);
    } catch (_) { /* best-effort */ }
    await graphPage.screenshot({
      path: `${SHOTS_DIR}/graph-desktop-focus.png`,
      fullPage: true,
    });

    // Tilt — drag to tilt the camera.
    try {
      await graphPage.mouse.move(640, 360);
      await graphPage.mouse.down();
      await graphPage.mouse.move(740, 300);
      await graphPage.mouse.up();
      await graphPage.waitForTimeout(200);
    } catch (_) { /* best-effort */ }
    await graphPage.screenshot({
      path: `${SHOTS_DIR}/graph-desktop-tilt.png`,
      fullPage: true,
    });
    await graphCtx.close();
  } finally {
    await browser.close();
    await server.shutdown();
  }
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------

async function main(): Promise<number> {
  try {
    await Deno.stat(DOCS_DIR);
  } catch {
    console.error(`docs/ folder not found at ${DOCS_DIR}`);
    return 1;
  }

  console.log("Capturing screenshots (Playwright)...");
  await captureScreenshots();

  console.log("Done.");
  return 0;
}

if (import.meta.main) {
  Deno.exit(await main());
}
