/**
 * Tests for the `actions/checkout` + `denoland/setup-deno` pair policy (#623).
 *
 * Five workflows open with the same two-step preamble: check the repository
 * out, then install Deno. The audit flagged the duplication, and the risk it
 * carries is drift — bumping the `denoland/setup-deno` pin or the requested
 * Deno version in four of five copies leaves one workflow silently running a
 * different toolchain, and nothing in CI notices.
 *
 * The duplication itself cannot be removed. A local composite action
 * (`uses: ./.github/actions/...`) is read from the workspace, so the runner
 * can only resolve it *after* `actions/checkout` has run — the checkout half
 * of the pair can never live inside it. A reusable workflow is called at the
 * job level and runs on its own runner, so it cannot prepare the environment
 * for the calling job's remaining steps either. See
 * `docs/archive/pr-summaries/pr-summary-623.md`.
 *
 * What is achievable is closing the drift gap the duplication creates, in the
 * idiom this repo already uses for `actions/checkout` (#293): the copies must
 * agree, and CI fails when one of them wanders off.
 *
 * Which Deno each copy installs, and that it checks the repository out first,
 * is enforced by `scripts/check-deno-pin.sh`, NEAT-AI-core's canonical checker
 * kept here as a byte-for-byte copy (NEAT-AI-core#1059). This file keeps only
 * the checks that script does not make: Deno is installed via
 * `denoland/setup-deno`, and every copy pins the same action SHA.
 */

import { assert, assertEquals } from "./test_helpers.ts";
import { collectActionRefs } from "./workflow_helpers.ts";

const SETUP_DENO = "denoland/setup-deno";

Deno.test("workflows install Deno via `denoland/setup-deno` (#623)", async () => {
  const refs = await collectActionRefs(SETUP_DENO);
  assert(
    refs.length > 0,
    `expected at least one ${SETUP_DENO} reference across the workflows`,
  );
});

Deno.test("all `denoland/setup-deno` references resolve to one SHA (#623)", async () => {
  const refs = await collectActionRefs(SETUP_DENO);
  const unique = [...new Set(refs.map(([, sha]) => sha))];
  assertEquals(
    unique.length,
    1,
    `Expected a single pinned ${SETUP_DENO} SHA across all workflows, found ${unique.length}:\n  ${
      refs.map(([file, sha]) => `${file}: ${sha}`).join("\n  ")
    }`,
  );
});
