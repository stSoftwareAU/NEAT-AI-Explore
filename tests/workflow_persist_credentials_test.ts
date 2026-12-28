/**
 * Tests that workflow checkout steps do not persist the GITHUB_TOKEN to disk.
 *
 * By default `actions/checkout` writes the workflow's GITHUB_TOKEN into
 * `.git/config` as an auth header, where any later step in the job — including
 * a compromised dependency or an injected script — can read it and act as the
 * token. A gate job that only reads the tree never pushes back to the repo and
 * never fetches private submodules, so the token does not need to persist.
 * Setting `persist-credentials: false` narrows the blast radius of a
 * compromised step.
 *
 * One data-driven suite replaces the nine near-identical per-workflow files
 * that previously carried this policy (#588); each case keeps its originating
 * issue reference as the step name, so the per-issue provenance survives.
 */

import { assert, assertEquals } from "./test_helpers.ts";
import {
  checkoutSteps,
  jobsWithCheckout,
  listWorkflowFiles,
  loadWorkflow,
} from "./workflow_helpers.ts";

interface Case {
  workflow: string;
  job: string;
  ref: string;
}

/** Jobs whose checkout must not leave the token on disk. */
const CASES: Case[] = [
  { workflow: "a11y.yml", job: "a11y", ref: "#455" },
  { workflow: "actionlint.yml", job: "actionlint", ref: "#456" },
  { workflow: "bash-syntax.yml", job: "bash-syntax", ref: "#588" },
  {
    workflow: "codeql.yml",
    job: "analyze",
    ref: "stSoftwareAU/VibeCoder#2716",
  },
  { workflow: "deno-quality.yml", job: "quality", ref: "#457" },
  { workflow: "dependency-audit.yml", job: "audit", ref: "#458" },
  { workflow: "dependency-review.yml", job: "dependency-review", ref: "#459" },
  {
    workflow: "dependency-quarantine.yml",
    job: "dependency-quarantine",
    ref: "#616",
  },
  { workflow: "deploy.yml", job: "build", ref: "#460" },
  { workflow: "shellcheck.yml", job: "shellcheck", ref: "#463" },
];

/**
 * Workflows deliberately outside the policy, each with the reason it is out.
 * A workflow that pushes back to the repository needs its credential to
 * survive the checkout step.
 */
const EXEMPT = new Map<string, string>([
  [
    "semver-bump.yml",
    "checks out with secrets.ACTIONS_PUSH and pushes the version bump back " +
    "to the PR branch, so the credential must persist",
  ],
  [
    "upgrade-dependencies.yml",
    "checks out with a push token and commits the weekly dependency bump, " +
    "so the credential must persist",
  ],
  [
    "gitleaks.yml",
    "checks out with fetch-depth: 0 for the secret scan and has never been " +
    "part of this policy; unchanged by the #588 consolidation",
  ],
]);

/**
 * Jobs that no longer check out themselves: the NEAT-AI-core action they call
 * does it with `persist-credentials: false`. Each must call that action, pinned
 * to a core commit SHA, and leave its checkout input at the default rather than
 * skip it for a checkout of its own.
 */
const CORE_ACTION_CASES = [
  {
    workflow: "markdown-lint.yml",
    job: "markdownlint",
    action: "markdown-lint",
    ref: "#461, NEAT-AI-core#1079",
  },
  {
    workflow: "semgrep.yml",
    job: "semgrep",
    action: "semgrep",
    ref: "#462, NEAT-AI-core#1106",
  },
];

Deno.test("jobs that run a core action check out through it", async (t) => {
  for (const c of CORE_ACTION_CASES) {
    await t.step(`${c.workflow} / ${c.job} (${c.ref})`, async () => {
      const wf = await loadWorkflow(c.workflow);
      const steps = wf.jobs?.[c.job]?.steps ?? [];
      const name = `stSoftwareAU/NEAT-AI-core/.github/actions/${c.action}`;
      const core = steps.filter((step) => {
        const [uses, pin] = (step.uses ?? "").split("@");
        return uses === name && /^[0-9a-f]{40}$/.test(pin ?? "");
      });
      assertEquals(
        core.length,
        1,
        `${c.job} must call core's action once, pinned to a 40-char commit SHA`,
      );
      assertEquals(
        core[0].with?.["checkout"],
        undefined,
        "core's action must do the checkout (its default)",
      );
      assertEquals(
        checkoutSteps(wf.jobs?.[c.job]).length,
        0,
        `${c.job} must not add its own checkout`,
      );
    });
  }
});

Deno.test("guarded jobs check out the repository", async (t) => {
  for (const c of CASES) {
    await t.step(`${c.workflow} / ${c.job} (${c.ref})`, async () => {
      const wf = await loadWorkflow(c.workflow);
      const steps = checkoutSteps(wf.jobs?.[c.job]);
      assert(
        steps.length > 0,
        `${c.job} job must have an actions/checkout step`,
      );
    });
  }
});

Deno.test("guarded checkouts do not persist the GITHUB_TOKEN to disk", async (t) => {
  for (const c of CASES) {
    await t.step(`${c.workflow} / ${c.job} (${c.ref})`, async () => {
      const wf = await loadWorkflow(c.workflow);
      const steps = checkoutSteps(wf.jobs?.[c.job]);
      assert(steps.length > 0, `${c.job} job must have a checkout step`);
      for (const step of steps) {
        assert(
          step.with !== undefined && step.with !== null,
          `${c.job} checkout must set \`with.persist-credentials: false\``,
        );
        assertEquals(
          step.with["persist-credentials"],
          false,
          `${c.job} checkout must set \`persist-credentials: false\` so the ` +
            "token is not written to .git/config",
        );
      }
    });
  }
});

Deno.test("every workflow checkout is guarded or documented as exempt (#588)", async () => {
  const covered = new Set(CASES.map((c) => `${c.workflow}:${c.job}`));
  const unguarded: string[] = [];
  for (const file of await listWorkflowFiles()) {
    if (EXEMPT.has(file)) continue;
    const wf = await loadWorkflow(file);
    for (const job of jobsWithCheckout(wf)) {
      if (!covered.has(`${file}:${job}`)) unguarded.push(`${file}: ${job}`);
    }
  }
  assertEquals(
    unguarded.length,
    0,
    "Every job that checks out the repository must appear in CASES or its " +
      `workflow in EXEMPT with a reason. Unguarded:\n  ${
        unguarded.join("\n  ")
      }`,
  );
});

Deno.test("no stale workflow entries in the policy tables (#588)", async () => {
  const present = new Set(await listWorkflowFiles());
  const missing = [
    ...CASES.map((c) => c.workflow),
    ...EXEMPT.keys(),
  ].filter((w) => !present.has(w));
  assertEquals(
    missing.length,
    0,
    `Policy tables name workflows that no longer exist: ${
      [...new Set(missing)].join(", ")
    }`,
  );
});
