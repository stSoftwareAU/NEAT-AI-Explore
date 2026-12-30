/** Contract tests for the raster helpers and the icons of scripts/render_icons.py. */

import { assert, assertEquals } from "./test_helpers.ts";
import { callPython } from "./python_helpers.ts";
import iconChecksums from "./fixtures/icon_rgba_sha256.json" with {
  type: "json",
};

const SCRIPT = "scripts/render_icons.py";

interface Pixels {
  w: number;
  h: number;
  data: Uint8ClampedArray<ArrayBuffer>;
}

function boxBlur({ w, h, data }: Pixels, radius: number): Pixels {
  const out = callPython<number[]>(SCRIPT, "box_blur", [...data], w, h, radius);
  return { w, h, data: new Uint8ClampedArray(out) };
}

function resizeBicubic(img: Pixels, w: number, h: number): Pixels {
  const out = callPython<number[]>(
    SCRIPT,
    "resize_bicubic",
    [...img.data],
    img.w,
    img.h,
    w,
    h,
  );
  return { w, h, data: new Uint8ClampedArray(out) };
}

function encodePng({ w, h, data }: Pixels): Uint8Array<ArrayBuffer> {
  return new Uint8Array(
    callPython<number[]>(SCRIPT, "encode_png", [...data], w, h),
  );
}

/** Whether `fn` made the Python raise a ValueError. */
function raisesValueError(fn: () => unknown): boolean {
  try {
    fn();
  } catch (e) {
    return String(e).includes("ValueError");
  }
  return false;
}

/** The unfiltered scanlines of a PNG that encode_png wrote. */
async function scanlines(png: Uint8Array<ArrayBuffer>): Promise<Uint8Array> {
  const length = new DataView(png.buffer, png.byteOffset).getUint32(33);
  const idat = new Blob([png.subarray(41, 41 + length)]);
  const raw = idat.stream().pipeThrough(new DecompressionStream("deflate"));
  return new Uint8Array(await new Response(raw).arrayBuffer());
}

function assertDeepEquals(actual: unknown, expected: unknown): void {
  assertEquals(JSON.stringify(actual), JSON.stringify(expected));
}

function solid(w: number, h: number, v: number): Pixels {
  return { w, h, data: new Uint8ClampedArray(w * h * 4).fill(v) };
}

Deno.test("boxBlur leaves a flat image unchanged", () => {
  assertDeepEquals(boxBlur(solid(8, 6, 200), 2).data, solid(8, 6, 200).data);
});

Deno.test("boxBlur spreads a single bright pixel evenly over its window", () => {
  const img = solid(9, 1, 0);
  img.data[4 * 4] = 90; // red channel of the centre pixel
  const out = boxBlur(img, 1);
  const red = [...out.data].filter((_, i) => i % 4 === 0);
  assertDeepEquals(red, [0, 0, 0, 30, 30, 30, 0, 0, 0]);
});

Deno.test("boxBlur rejects a negative or fractional radius", () => {
  for (const r of [-1, 1.5]) {
    const raised = raisesValueError(() => boxBlur(solid(2, 2, 0), r));
    assert(raised, `radius ${r} should raise ValueError`);
  }
});

Deno.test("resizeBicubic keeps a flat colour and hits the target size", () => {
  const out = resizeBicubic(solid(64, 64, 123), 16, 16);
  assertDeepEquals([out.w, out.h, out.data.length], [16, 16, 16 * 16 * 4]);
  assert(out.data.every((v) => v === 123));
});

Deno.test("resizeBicubic rejects a zero-sized target", () => {
  assert(raisesValueError(() => resizeBicubic(solid(4, 4, 0), 0, 4)));
});

Deno.test("boxBlur blurs both axes of a 2-D image", () => {
  const img = solid(3, 3, 0);
  img.data[(1 * 3 + 1) * 4] = 90; // red channel of the centre pixel
  const red = [...boxBlur(img, 1).data].filter((_, i) => i % 4 === 0);
  assertDeepEquals(red, [10, 10, 10, 10, 10, 10, 10, 10, 10]);
});

Deno.test("resizeBicubic resamples a 2-D gradient on each axis", () => {
  const img = solid(8, 4, 0);
  for (let y = 0; y < 4; y++) {
    for (let x = 0; x < 8; x++) {
      const i = (y * 8 + x) * 4;
      img.data[i] = x * 32;
      img.data[i + 1] = y * 64;
    }
  }
  const out = resizeBicubic(img, 4, 2);
  assertDeepEquals([out.w, out.h], [4, 2]);
  const px = (x: number, y: number, c: number) => out.data[(y * 4 + x) * 4 + c];
  for (let y = 0; y < 2; y++) {
    assertDeepEquals([0, 1, 2, 3].map((x) => px(x, y, 0)), [16, 80, 144, 208]);
    for (let x = 0; x < 4; x++) assertEquals(px(x, y, 1), y === 0 ? 33 : 159);
  }
});

Deno.test("encodePng output decodes through the platform decoder", async () => {
  const img = solid(3, 2, 0);
  img.data.set([
    255,
    0,
    0,
    255,
    0,
    255,
    0,
    128,
    0,
    0,
    255,
    255,
    10,
    20,
    30,
    40,
    50,
    60,
    70,
    80,
    90,
    100,
    110,
    120,
  ]);
  const png = encodePng(img);
  assertDeepEquals([...png.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  const dv = new DataView(png.buffer, png.byteOffset);
  // IHDR: width/height at 16..24, then bit depth 8, RGBA (6), deflate, filter 0, no interlace.
  assertDeepEquals([dv.getUint32(16), dv.getUint32(20)], [3, 2]);
  assertDeepEquals([...png.subarray(24, 29)], [8, 6, 0, 0, 0]);
  // createImageBitmap verifies chunk CRCs, so a wrong crc32 is rejected here.
  const bmp = await createImageBitmap(
    new Blob([png], { type: "image/png" }),
  );
  assertDeepEquals([bmp.width, bmp.height], [3, 2]);
  bmp.close();
  // Decode the IDAT payload and compare both scanlines (filter byte 0 each).
  const raw = await scanlines(png);
  assertEquals(raw.length, 2 * (3 * 4 + 1));
  assertEquals(raw[0], 0);
  assertDeepEquals([...raw.subarray(1, 13)], [...img.data.subarray(0, 12)]);
  assertEquals(raw[13], 0);
  assertDeepEquals([...raw.subarray(14, 26)], [...img.data.subarray(12, 24)]);
});

Deno.test("encodePng output with a corrupted IHDR CRC is rejected by the decoder", async () => {
  const png = encodePng(solid(3, 2, 7));
  png[32] ^= 0xff; // last IHDR CRC byte
  let threw = false;
  try {
    await createImageBitmap(new Blob([png], { type: "image/png" }));
  } catch {
    threw = true;
  }
  assert(threw, "decoder should reject a bad CRC (positive control)");
});

Deno.test("encodePng rejects a buffer that does not match the size", () => {
  const short = { w: 2, h: 2, data: new Uint8ClampedArray(4) };
  assert(raisesValueError(() => encodePng(short)));
});

/** Every file below `dir`, by its path inside it. */
async function readTree(
  dir: string,
  prefix = "",
): Promise<Map<string, Uint8Array<ArrayBuffer>>> {
  const files = new Map<string, Uint8Array<ArrayBuffer>>();
  for await (const entry of Deno.readDir(dir)) {
    const path = `${dir}/${entry.name}`;
    const name = `${prefix}${entry.name}`;
    if (entry.isDirectory) {
      for (const [k, v] of await readTree(path, `${name}/`)) files.set(k, v);
    } else {
      files.set(name, await Deno.readFile(path));
    }
  }
  return files;
}

async function sha256(data: BufferSource): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return digest.toHex();
}

/** The RGBA pixels of a PNG that encode_png wrote. */
async function rgba(
  png: Uint8Array<ArrayBuffer>,
): Promise<Uint8Array<ArrayBuffer>> {
  const row = new DataView(png.buffer, png.byteOffset).getUint32(16) * 4;
  const raw = await scanlines(png);
  const height = raw.length / (row + 1);
  const out = new Uint8Array(row * height);
  for (let y = 0; y < height; y++) {
    const start = y * (row + 1);
    assertEquals(raw[start], 0, "every scanline is unfiltered");
    out.set(raw.subarray(start + 1, start + 1 + row), y * row);
  }
  return out;
}

Deno.test("render_icons.py draws the pinned pixels, and the same bytes each run", async () => {
  const root = await Deno.makeTempDir({ prefix: "render-icons-" });
  try {
    const runs = await Promise.all(["a", "b"].map(async (name) => {
      const { success, stderr } = await new Deno.Command("python3", {
        args: [SCRIPT, `${root}/${name}`],
      }).output();
      assert(success, new TextDecoder().decode(stderr));
      return await readTree(`${root}/${name}`);
    }));
    const [first, second] = runs;

    // The checksums are of the RGBA pixels that the TypeScript generator drew
    // before #733 replaced it. PNG bytes would also depend on the zlib build.
    const expected = Object.entries(iconChecksums);
    assertDeepEquals(
      [...first.keys()].sort(),
      ["favicon.ico", ...expected.map(([name]) => `icons/${name}`)].sort(),
    );
    for (const [name, checksum] of expected) {
      const pixels = await rgba(first.get(`icons/${name}`)!);
      assertEquals(await sha256(pixels), checksum, `${name} has changed`);
    }

    // The favicon holds the three smallest icons as they are.
    const favicon = first.get("favicon.ico")!;
    const dv = new DataView(favicon.buffer, favicon.byteOffset);
    assertDeepEquals([0, 2, 4].map((at) => dv.getUint16(at, true)), [0, 1, 3]);
    for (const [i, size] of [16, 32, 48].entries()) {
      const entry = 6 + i * 16;
      assertDeepEquals([favicon[entry], favicon[entry + 1]], [size, size]);
      const start = dv.getUint32(entry + 12, true);
      const image = favicon.slice(start, start + dv.getUint32(entry + 8, true));
      const icon = first.get(`icons/icon-${size}x${size}.png`)!;
      assertEquals(await sha256(image), await sha256(icon));
    }

    assertDeepEquals([...second.keys()].sort(), [...first.keys()].sort());
    for (const [name, bytes] of first) {
      assertEquals(await sha256(second.get(name)!), await sha256(bytes), name);
    }
  } finally {
    await Deno.remove(root, { recursive: true });
  }
});
