// The way to MathHarness. Its rules are not copied here: every write and every command is put to `mh hook`,
// the command MathHarness ships for exactly this (Claude Code calls it the same way).

import { spawnSync } from "node:child_process";
import {
  copyFileSync,
  existsSync,
  mkdtempSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import os from "node:os";
import path from "node:path";

/** The MathHarness project a folder belongs to: the nearest folder upwards with an `mh.toml`. */
export function project(cwd) {
  for (let dir = path.resolve(cwd); ; dir = path.dirname(dir)) {
    if (existsSync(path.join(dir, "mh.toml"))) return dir;
    if (dir === path.dirname(dir)) return "";
  }
}

/** The `mh` program: `MH_BIN` if it is set, else `mh` on the PATH. */
export const program = (env = process.env) => env.MH_BIN || "mh";

function ask(event, payload, cwd, env) {
  const run = spawnSync(program(env), ["hook", event], {
    cwd,
    env,
    input: JSON.stringify(payload),
    encoding: "utf8",
    timeout: 20000,
  });
  if (run.error)
    return {
      failed:
        run.error.code === "ENOENT"
          ? "the `mh` command is not installed or not on the PATH"
          : String(run.error.message),
    };
  if (run.status !== 0)
    return {
      failed: (run.stderr || `mh hook ended with ${run.status}`)
        .trim()
        .slice(-300),
    };
  const text = run.stdout.trim();
  if (!text) return { answer: {} };
  try {
    return { answer: JSON.parse(text).hookSpecificOutput ?? {} };
  } catch {
    return { failed: "mh hook gave an answer that cannot be read" };
  }
}

/** pi's tools under the names MathHarness's hook knows. */
function translate(tool, input) {
  if (tool === "bash")
    return {
      tool_name: "Bash",
      tool_input: { command: String(input.command ?? "") },
    };
  const file_path = String(input.path ?? "").replace(/^@/, "");
  if (tool === "write")
    return {
      tool_name: "Write",
      tool_input: { file_path, content: String(input.content ?? "") },
    };
  const edits = Array.isArray(input.edits) ? input.edits : [input];
  return {
    tool_name: "Edit",
    tool_input: {
      file_path,
      old_string: edits.map((e) => String(e?.oldText ?? "")).join("\n"),
      new_string: edits.map((e) => String(e?.newText ?? "")).join("\n"),
    },
  };
}

/**
 * What MathHarness says to a tool call (`bash`, `write` or `edit`).
 * @returns {{ decision: "allow" | "deny" | "theirs" | "failed", reason: string }}
 * "theirs": it would record the mathematician's own word (MathHarness answers "ask"). "failed": MathHarness
 * could not be asked; the caller must not run the tool.
 */
export function rule(tool, input, cwd, env = process.env) {
  const { answer, failed } = ask(
    "pre-tool",
    { ...translate(tool, input), cwd },
    cwd,
    env,
  );
  if (failed) return { decision: "failed", reason: failed };
  const reason = String(answer.permissionDecisionReason ?? "");
  if (answer.permissionDecision === "deny") return { decision: "deny", reason };
  if (answer.permissionDecision === "ask")
    return { decision: "theirs", reason };
  return { decision: "allow", reason: "" };
}

/** What an agent reads when a session opens: `mh brief`, as MathHarness words it. Empty if it cannot be had. */
export function brief(cwd, env = process.env) {
  const { answer } = ask("session-start", { source: "startup" }, cwd, env);
  return String(answer?.additionalContext ?? "");
}

/**
 * Whether the question counts as accepted, as MathHarness reads it: "as accepted", "not accepted yet",
 * "CHANGED since it was accepted", or "" when MathHarness cannot say.
 */
export function question(dir, env = process.env) {
  const run = spawnSync(program(env), ["-C", dir, "problem", "show"], {
    env,
    encoding: "utf8",
    timeout: 20000,
  });
  if (run.error || run.status !== 0) return "";
  return /\(([^()]+)\)\s*$/.exec(run.stdout)?.[1] ?? "";
}

/**
 * Whether a new text of mh.toml leaves the question as it is: accepted stays accepted, and not accepted stays
 * so, because accepting is the mathematician's. MathHarness reads the new text itself, in a scratch folder.
 */
export function keeps(root, text, env = process.env) {
  const before = question(root, env);
  if (!before) return false;
  const dir = mkdtempSync(path.join(os.tmpdir(), "pi-math-"));
  try {
    writeFileSync(path.join(dir, "mh.toml"), text);
    if (existsSync(path.join(root, "PROBLEM.md")))
      copyFileSync(path.join(root, "PROBLEM.md"), path.join(dir, "PROBLEM.md"));
    return question(dir, env) === before;
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}
