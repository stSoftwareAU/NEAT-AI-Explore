/** Deployment Environment and Pages authentication contract (#688). */
import { parse as parseYaml } from "@std/yaml";
import { assert, assertEquals } from "./test_helpers.ts";
import { loadWorkflow, type Workflow } from "./workflow_helpers.ts";

/** Read the job binding, never a similarly named step or workflow variable. */
function environmentError(wf: Workflow): string | null {
  const job = wf.jobs?.deploy as { environment?: unknown } | undefined;
  const environment = job?.environment;
  const name = typeof environment === "string"
    ? environment
    : (environment as { name?: unknown } | null)?.name;
  return name === "production"
    ? null
    : "deploy.yml jobs.deploy must bind to the production Environment";
}

Deno.test("deploy job binds to production (#688)", async () => {
  assertEquals(environmentError(await loadWorkflow("deploy.yml")), null);
});

Deno.test("deployment binding accepts scalar, mapping and wrapped YAML forms", () => {
  for (
    const yaml of [
      "jobs: {deploy: {environment: production}}",
      `jobs:
  deploy:
    # Environment policy applies to the job.
    # Pages supports a custom Environment name.
    environment:
      name: production
      url: https://example.com
    steps:
      - name: Example
        run: |
          echo production
`,
      `jobs:
  deploy:
    environment: >-
      production
`,
    ]
  ) {
    assertEquals(environmentError(parseYaml(yaml) as Workflow), null);
  }
});

Deno.test("deployment binding rejects missing, wrong and misplaced Environments", () => {
  for (
    const yaml of [
      "{}",
      "jobs: {publish: {environment: production}}",
      "jobs: {deploy: {}}",
      "jobs: {deploy: {environment: null}}",
      "jobs: {deploy: {environment: github-pages}}",
      "jobs: {deploy: {environment: {name: staging}}}",
      "jobs: {deploy: {environment: {url: https://example.com}}}",
      "jobs: {deploy: {environment: [production]}}",
      "jobs: {deploy: {env: {environment: production}}}",
      `jobs:
  deploy:
    # environment: production
    steps:
      - name: Example
        run: |
          echo 'environment: production'
`,
    ]
  ) {
    const wf = parseYaml(yaml) as Workflow;
    assertEquals(
      environmentError(wf),
      "deploy.yml jobs.deploy must bind to the production Environment",
    );
    // The same fixture with the job binding repaired must pass.
    wf.jobs = {
      ...wf.jobs,
      deploy: { ...wf.jobs?.deploy, environment: "production" },
    } as Workflow["jobs"];
    assertEquals(environmentError(wf), null);
  }
});

Deno.test("deployment retains the Develop push path and manual dispatch (#688)", async () => {
  const wf = await loadWorkflow("deploy.yml");
  const triggers = wf.on as Record<string, unknown>;
  assertEquals(
    Object.keys(triggers).sort().join(","),
    "push,workflow_dispatch",
  );
  const push = triggers.push as Record<string, unknown>;
  assertEquals(Object.keys(push).sort().join(","), "branches,paths");
  assertEquals(JSON.stringify(push.branches), '["Develop"]');
  assertEquals(
    JSON.stringify(push.paths),
    JSON.stringify([
      "docs/**",
      "scripts/inject_build_id.py",
      "scripts/vendored_libraries.py",
      "version.json",
      ".github/workflows/deploy.yml",
    ]),
  );
  assertEquals(triggers.workflow_dispatch, null);
});

Deno.test("deployment retains GitHub Pages authentication permissions (#688)", async () => {
  const wf = await loadWorkflow("deploy.yml");
  const permissions =
    (wf as { permissions?: Record<string, string> }).permissions;
  const job = wf.jobs?.deploy as {
    permissions?: Record<string, string>;
  } | undefined;
  assert(permissions, "deployment must declare workflow permissions");
  for (const actual of [permissions, job?.permissions ?? permissions]) {
    assertEquals(
      Object.keys(actual).sort().join(","),
      "contents,id-token,pages",
    );
    assertEquals(actual.contents, "read");
    assertEquals(actual.pages, "write");
    assertEquals(actual["id-token"], "write");
  }
});

Deno.test("the Pages artefact is uploaded and deployed by separate jobs", async () => {
  const wf = await loadWorkflow("deploy.yml");
  const jobsUsing = (action: string) =>
    Object.entries(wf.jobs ?? {})
      .filter(([, job]) =>
        (job.steps ?? []).some((step) =>
          typeof step.uses === "string" && step.uses.startsWith(`${action}@`)
        )
      )
      .map(([name]) => name)
      .join(",");
  assertEquals(jobsUsing("actions/upload-pages-artifact"), "build");
  assertEquals(jobsUsing("actions/deploy-pages"), "deploy");
  assertEquals((wf.jobs?.deploy as { needs?: unknown }).needs, "build");
});
