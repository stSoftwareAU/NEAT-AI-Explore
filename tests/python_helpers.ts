/**
 * Call a function inside one of the repository's Python scripts (#702).
 */

// runpy's default run name is not `__main__`, so the script's CLI never fires,
// and run_path writes no bytecode into the tree. Bytes come back as an array.
const CALL = `
import json, runpy, sys
namespace = runpy.run_path(sys.argv[1])
result = namespace[sys.argv[2]](*json.loads(sys.argv[3]))
print(json.dumps(result, default=list))
`;

/** Return `fn(...args)` from `script`; throws with stderr when it fails. */
export function callPython<T>(
  script: string,
  fn: string,
  ...args: unknown[]
): T {
  const out = new Deno.Command("python3", {
    args: ["-c", CALL, script, fn, JSON.stringify(args)],
    stdout: "piped",
    stderr: "piped",
  }).outputSync();
  const decoder = new TextDecoder();
  if (!out.success) {
    throw new Error(`${fn}() failed: ${decoder.decode(out.stderr)}`);
  }
  return JSON.parse(decoder.decode(out.stdout)) as T;
}
