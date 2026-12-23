/**
 * Tests for the workflow action SHA pinning policy (#190).
 *
 * Every `uses:` reference in `.github/workflows/*.yml` must be pinned to a
 * 40-character commit SHA. Mutable tag references (e.g. `@v4`, `@v7`,
 * `@v4.1.1`) can be retagged by a compromised maintainer to point at a
 * malicious commit — the canonical supply-chain attack vector for GitHub
 * Actions. Pinning to a SHA forecloses that path.
 *
 * This file deliberately consolidates the SHA-pin check into a single
 * parser-walk across every workflow (Issue #263). Per-workflow grep-style
 * substring assertions on `run:` blocks are gone; the workflow either runs
 * in CI with a pinned action or it doesn't, and one parser-walk catches the
 * whole class.
 *
 * One first-party reference is exempt: NEAT-AI-core's family Markdown lint
 * composite action at `@Develop` (NEAT-AI-core#1079), so a bump to the pins it
 * holds is one change in core; core's Develop is review-protected. Only that
 * exact reference qualifies.
 */

import { parse as parseYaml } from "@std/yaml";
import { assert } from "./test_helpers.ts";

interface WorkflowStep {
  uses?: string;
  name?: string;
  run?: string;
}

interface WorkflowJob {
  steps?: WorkflowStep[];
}

interface Workflow {
  jobs?: Record<string, WorkflowJob>;
}

const WORKFLOWS_DIR = new URL("../.github/workflows/", import.meta.url);
const SHA_PATTERN = /^[0-9a-f]{40}$/;

/** The one `uses:` reference allowed to follow a branch (NEAT-AI-core#1079). */
const CORE_MARKDOWN_LINT_ACTION =
  "stSoftwareAU/NEAT-AI-core/.github/actions/markdown-lint@Develop";

/** True when `uses` is SHA-pinned or is exactly core's Markdown lint action. */
function isPinnedOrExempt(uses: string): boolean {
  if (uses === CORE_MARKDOWN_LINT_ACTION) return true;
  return SHA_PATTERN.test(uses.split("@")[1] ?? "");
}

async function listWorkflowFiles(): Promise<string[]> {
  const files: string[] = [];
  for await (const entry of Deno.readDir(WORKFLOWS_DIR)) {
    if (!entry.isFile) continue;
    if (!entry.name.endsWith(".yml") && !entry.name.endsWith(".yaml")) continue;
    files.push(entry.name);
  }
  files.sort();
  return files;
}

async function loadWorkflow(name: string): Promise<Workflow> {
  const url = new URL(name, WORKFLOWS_DIR);
  const text = await Deno.readTextFile(url);
  return parseYaml(text) as Workflow;
}

function collectUses(wf: Workflow): string[] {
  const out: string[] = [];
  for (const job of Object.values(wf.jobs ?? {})) {
    for (const step of job?.steps ?? []) {
      if (typeof step.uses === "string" && step.uses.length > 0) {
        out.push(step.uses);
      }
    }
  }
  return out;
}

Deno.test("every workflow pins every action `uses:` to a 40-char commit SHA (#190)", async () => {
  const files = await listWorkflowFiles();
  assert(files.length > 0, "expected at least one workflow file");

  const failures: string[] = [];
  for (const file of files) {
    const wf = await loadWorkflow(file);
    for (const uses of collectUses(wf)) {
      const ref = uses.split("@")[1] ?? "";
      if (!isPinnedOrExempt(uses)) {
        failures.push(`${file}: '${uses}' — ref '${ref}' is not a 40-char SHA`);
      }
    }
  }

  assert(
    failures.length === 0,
    `Unpinned actions found (must use 40-char commit SHA):\n  ${
      failures.join("\n  ")
    }`,
  );
});

Deno.test("only core's Markdown lint action at @Develop is exempt (NEAT-AI-core#1079)", () => {
  assert(isPinnedOrExempt(CORE_MARKDOWN_LINT_ACTION), "core action exempt");
  assert(
    isPinnedOrExempt(
      "actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd",
    ),
    "SHA pin accepted",
  );
  for (
    const uses of [
      "stSoftwareAU/NEAT-AI-core/.github/actions/markdown-lint@main",
      "stSoftwareAU/NEAT-AI-core/.github/actions/markdown-lint",
      "stSoftwareAU/NEAT-AI-other/.github/actions/markdown-lint@Develop",
      "stSoftwareAU/NEAT-AI-core/.github/actions/other@Develop",
      "stSoftwareAU/NEAT-AI-core/.github/actions/markdown-lint/sub@Develop",
      "actions/checkout@Develop",
      "actions/checkout@v6",
    ]
  ) {
    assert(!isPinnedOrExempt(uses), `'${uses}' must not be exempt`);
  }
});
