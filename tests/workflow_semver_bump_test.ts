/**
 * Behaviour tests for the run scripts in `.github/workflows/semver-bump.yml`
 * (#702): each real step is executed with bash in throwaway git repositories.
 */

import { loadWorkflow } from "./workflow_helpers.ts";
import { assert, assertEquals } from "./test_helpers.ts";

const GUARD_SCRIPT =
  new URL("../scripts/check_version_no_downgrade.py", import.meta.url)
    .pathname;

async function stepScript(name: string): Promise<string> {
  const wf = await loadWorkflow("semver-bump.yml");
  const step = wf.jobs?.["update-version"]?.steps?.find((s) => s.name === name);
  assert(step?.run, `semver-bump.yml has no run step named "${name}"`);
  return step!.run!;
}

function git(cwd: string, ...args: string[]): void {
  const out = new Deno.Command("git", {
    args,
    cwd,
    stdout: "piped",
    stderr: "piped",
  }).outputSync();
  if (!out.success) {
    throw new Error(
      `git ${args.join(" ")} failed: ${new TextDecoder().decode(out.stderr)}`,
    );
  }
}

function identify(repo: string): void {
  git(repo, "config", "user.email", "test@example.com");
  git(repo, "config", "user.name", "Test");
}

const versionJson = (version: string) => JSON.stringify({ version }) + "\n";

/**
 * Run `fn` in a clone, on a feature branch carrying `head`, of an `origin`
 * whose `Develop` carries `base`. Both are raw `version.json` text.
 */
async function withClone(
  base: string,
  head: string,
  fn: (repo: string, root: string) => Promise<void>,
): Promise<void> {
  const root = await Deno.makeTempDir({ prefix: "semver-bump-" });
  try {
    const origin = `${root}/origin`;
    const repo = `${root}/repo`;
    git(root, "init", "--quiet", "--initial-branch", "Develop", origin);
    identify(origin);
    await Deno.writeTextFile(`${origin}/version.json`, base);
    git(origin, "add", "version.json");
    git(origin, "commit", "--quiet", "-m", "base");
    git(root, "clone", "--quiet", origin, repo);
    identify(repo);
    git(repo, "checkout", "--quiet", "-b", "feature");
    await Deno.writeTextFile(`${repo}/version.json`, head);
    git(repo, "commit", "--quiet", "--allow-empty", "-am", "head");
    await fn(repo, root);
  } finally {
    await Deno.remove(root, { recursive: true });
  }
}

/** Execute a workflow step's script the way the runner does. */
async function runStep(
  name: string,
  cwd: string,
  env: Record<string, string>,
): Promise<{ code: number; output: string }> {
  const out = await new Deno.Command("bash", {
    args: ["-e", "-c", await stepScript(name)],
    cwd,
    env,
    stdout: "piped",
    stderr: "piped",
  }).output();
  const decoder = new TextDecoder();
  return {
    code: out.code,
    output: decoder.decode(out.stdout) + decoder.decode(out.stderr),
  };
}

/** The `GITHUB_OUTPUT` written by "Check Version Update". */
async function checkOutputs(base: string, head: string): Promise<string> {
  let outputs = "";
  await withClone(base, head, async (repo, root) => {
    const result = await runStep("Check Version Update", repo, {
      BASE_REF: "Develop",
      RUNNER_TEMP: root,
      GITHUB_OUTPUT: `${root}/github_output`,
    });
    assertEquals(result.code, 0, result.output);
    outputs = await Deno.readTextFile(`${root}/github_output`);
  });
  return outputs;
}

Deno.test("Check Version Update asks for a bump when versions are equal", async () => {
  assertEquals(
    await checkOutputs(versionJson("0.1.9"), versionJson("0.1.9")),
    "needs_update=true\nbase_version=0.1.9\n",
  );
});

Deno.test("Check Version Update skips when the PR changed the version", async () => {
  assertEquals(
    await checkOutputs(versionJson("0.1.9"), versionJson("0.2.0")),
    "needs_update=false\n",
  );
});

Deno.test("Check Version Update skips when the base version is unreadable", async () => {
  assertEquals(
    await checkOutputs("not json\n", versionJson("0.1.9")),
    "needs_update=false\n",
  );
});

Deno.test("Update Patch Version bumps the patch and preserves the rest", async () => {
  const before = '{\n  "version": "0.1.9",\n  "note": "é"\n}\n';
  await withClone(before, before, async (repo) => {
    const result = await runStep("Update Patch Version", repo, {
      BASE_VERSION: "0.1.9",
    });
    assertEquals(result.code, 0, result.output);
    assertEquals(
      await Deno.readTextFile(`${repo}/version.json`),
      '{\n  "version": "0.1.10",\n  "note": "é"\n}\n',
    );
  });
});

Deno.test("Reject Version Downgrade fails a version behind the base", async () => {
  for (const [head, code] of [["0.1.8", 1], ["0.1.9", 0]] as const) {
    await withClone(
      versionJson("0.1.9"),
      versionJson(head),
      async (repo) => {
        await Deno.mkdir(`${repo}/scripts`);
        await Deno.copyFile(
          GUARD_SCRIPT,
          `${repo}/scripts/check_version_no_downgrade.py`,
        );
        const result = await runStep("Reject Version Downgrade", repo, {
          BASE_REF: "Develop",
        });
        assertEquals(result.code, code, result.output);
      },
    );
  }
});

Deno.test("the bump is pushed by core's shared action, which fails when the push does", async () => {
  const wf = await loadWorkflow("semver-bump.yml");
  const steps = wf.jobs?.["update-version"]?.steps ?? [];
  const push = steps.find((s) =>
    s.uses?.startsWith("stSoftwareAU/NEAT-AI-core/.github/actions/bot-push@")
  );
  assertEquals(push?.with?.["add-paths"], "version.json");
  for (const step of steps) {
    assert(
      !step.run?.includes("git push"),
      `"${step.name}" must leave the push to core's bot-push action`,
    );
  }
});
