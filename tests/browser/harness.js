/**
 * Runs one test file in the page that `scripts/browser_tests.py` opens (#717).
 *
 * A test file registers its cases with `test(name, body)`. The page runs them
 * in order, sends the result to the runner and moves on to the next file, so
 * every file starts with a clean document.
 */

// Taken now, because a test may replace them.
const { location } = globalThis;
const fetch = globalThis.fetch.bind(globalThis);

const cases = [];
const settled = Symbol("every rejection before this one is announced");
let announced;

/** Registers a case. It fails if `body` throws or its promise rejects. */
export function test(name, body) {
  cases.push({ name, body });
}

function describe(error) {
  if (!(error instanceof Error)) return String(error);
  // A stack starts with the message, except for a file that did not parse.
  const stack = error.stack ?? "";
  const summary = `${error.name}: ${error.message}`;
  return stack.startsWith(summary) ? stack : `${summary}\n${stack}`.trim();
}

/**
 * Waits until the page has announced every rejection that nobody handled.
 *
 * That happens in a later task, in order, so our own rejection comes last.
 */
function settle() {
  return new Promise((resolve) => {
    announced = resolve;
    Promise.reject(settled);
  });
}

/** Loads a test file, runs its cases and reports to the runner. */
export async function run(file) {
  const failures = [];
  let running = "outside a case";
  const uncaught = (error) =>
    failures.push({ name: running, error: `Uncaught ${describe(error)}` });
  addEventListener("error", (event) => uncaught(event.error ?? event.message));
  addEventListener("unhandledrejection", (event) => {
    if (event.reason !== settled) return uncaught(event.reason);
    event.preventDefault();
    announced();
  });

  try {
    await import(file);
  } catch (error) {
    failures.push({ name: "the file did not load", error: describe(error) });
  }
  await settle();
  for (const { name, body } of cases) {
    running = name;
    try {
      await body();
    } catch (error) {
      failures.push({ name, error: describe(error) });
    }
    await settle();
  }

  const response = await fetch("/browser-tests/report", {
    method: "POST",
    body: JSON.stringify({ file, cases: cases.length, failures }),
  });
  const { next } = await response.json();
  if (next) location.replace(next);
}
