/**
 * A page of its own for code that works on the page it is loaded in: it reads
 * the global `document`, keeps state in `localStorage` or starts by itself.
 */

/**
 * Opens `html` in a frame.
 *
 * `importModule(path)` loads a module inside the frame, so that its globals are
 * the frame's. `path` is one the runner's server knows, such as
 * `/docs/shared/theme.js`. Call `close()` when done.
 */
export async function openFrame(html) {
  const frame = document.createElement("iframe");
  const loaded = new Promise((resolve) => {
    frame.addEventListener("load", resolve, { once: true });
  });
  frame.srcdoc = html;
  document.body.append(frame);
  await loaded;
  const window = frame.contentWindow;
  return {
    window,
    document: window.document,
    importModule: new window.Function("path", "return import(path);"),
    close: () => frame.remove(),
  };
}
