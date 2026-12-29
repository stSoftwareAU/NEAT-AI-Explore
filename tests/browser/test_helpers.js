/** Assertions shared by the browser tests. */

/** Asserts that a condition is truthy. */
export function assert(condition, message) {
  if (!condition) throw new Error(message ?? "Assertion failed");
}

/** Asserts strict equality (===) between two values. */
export function assertEquals(actual, expected, message) {
  if (actual !== expected) {
    throw new Error(
      message ??
        `Assertion failed: expected ${JSON.stringify(expected)} but got ${
          JSON.stringify(actual)
        }`,
    );
  }
}

/** Asserts that two numbers are within a tolerance of each other. */
export function approx(actual, expected, tol = 1e-9, message) {
  if (Math.abs(actual - expected) > tol) {
    throw new Error(
      message ?? `Expected ~${expected} but got ${actual} (tol=${tol})`,
    );
  }
}
