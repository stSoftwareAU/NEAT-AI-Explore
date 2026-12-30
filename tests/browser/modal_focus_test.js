/**
 * Tests for docs/shared/modal_focus.js — pure focus-management helpers.
 *
 * They cover the exports and the edge cases that need no document.
 */

import { test } from "./harness.js";
import { assert, assertEquals } from "./test_helpers.js";
import {
  FOCUSABLE_SELECTOR,
  getFocusableElements,
  getInitialFocusTarget,
  installFocusTrap,
} from "../../docs/shared/modal_focus.js";

test("FOCUSABLE_SELECTOR includes all expected interactive element selectors", () => {
  const expected = [
    "a[href]",
    "button:not([disabled])",
    "input:not([disabled])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    '[tabindex]:not([tabindex="-1"])',
  ];
  for (const s of expected) {
    assert(
      FOCUSABLE_SELECTOR.includes(s),
      `Expected FOCUSABLE_SELECTOR to include "${s}"`,
    );
  }
});

test("getFocusableElements returns empty array for null", () => {
  const result = getFocusableElements(null);
  assert(Array.isArray(result), "Expected an array");
  assertEquals(result.length, 0);
});

test("getFocusableElements returns empty array for undefined", () => {
  const result = getFocusableElements(undefined);
  assert(Array.isArray(result), "Expected an array");
  assertEquals(result.length, 0);
});

test("getFocusableElements returns empty array for object without querySelectorAll", () => {
  const result = getFocusableElements({});
  assert(Array.isArray(result), "Expected an array");
  assertEquals(result.length, 0);
});

test("getInitialFocusTarget returns null for null", () => {
  assertEquals(getInitialFocusTarget(null), null);
});

test("getInitialFocusTarget returns null for undefined", () => {
  assertEquals(getInitialFocusTarget(undefined), null);
});

test("installFocusTrap returns no-op cleanup for null container", () => {
  const cleanup = installFocusTrap(null);
  assertEquals(typeof cleanup, "function");
  cleanup();
});

test("installFocusTrap returns no-op cleanup for undefined container", () => {
  const cleanup = installFocusTrap(undefined);
  assertEquals(typeof cleanup, "function");
  cleanup();
});

test("getFocusableElements works with a mock container", () => {
  const mockBtn = { tagName: "BUTTON" };
  const mockContainer = {
    querySelectorAll: (_sel) => [mockBtn],
  };
  const result = getFocusableElements(mockContainer);
  assertEquals(result.length, 1);
  assertEquals(result[0], mockBtn);
});

test("getInitialFocusTarget returns first focusable element from mock", () => {
  const mockClose = { tagName: "BUTTON", id: "close" };
  const mockMore = { tagName: "BUTTON", id: "more" };
  const mockContainer = {
    querySelectorAll: (_sel) => [mockClose, mockMore],
  };
  const target = getInitialFocusTarget(mockContainer);
  assertEquals(target, mockClose);
});

test("getInitialFocusTarget returns null when container has no focusable children", () => {
  const mockContainer = {
    querySelectorAll: (_sel) => [],
  };
  const target = getInitialFocusTarget(mockContainer);
  assertEquals(target, null);
});
