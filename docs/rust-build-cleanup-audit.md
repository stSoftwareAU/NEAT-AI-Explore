# Rust build artefact audit

Part of [NEAT-AI #4212](https://github.com/stSoftwareAU/NEAT-AI/issues/4212).

On 5 December 2026, Explore at `7fc1443a231b93dacbd4c13b0f8d0390e5ab7761` had no
automation that owns Rust build output. No cleanup code is needed for this
revision.

The tracked tree contains no Cargo manifests or Rust sources. `deno.json` tasks
and `quality.sh` run Deno and shell checks. `helpers/server.sh` serves the
static site with Deno. `.github/workflows/deploy.yml` injects a build ID and
generates an SBOM with Deno before publishing `docs/`. Searches of tracked
scripts, workflows and configuration found no Cargo, rustup or wasm-pack build
invocation.

Discovery and scorer references describe data producers, not builds invoked by
Explore. Snapshots and other reusable viewer data remain untouched. If a future
entry point starts compiling Rust, give it explicit target ownership and reuse
the family's canonical build cleanup helper; do not sweep shared targets,
installed executables, toolchains or input data.
