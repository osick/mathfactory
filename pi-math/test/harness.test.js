import assert from "node:assert/strict";
import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import * as harness from "../lib/harness.js";

/** A folder with a program that stands in for `mh`: it keeps what it is asked and answers what the test says. */
function stand(t) {
  const dir = mkdtempSync(path.join(os.tmpdir(), "pi-math-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const mh = path.join(dir, "mh");
  writeFileSync(
    mh,
    `#!/bin/sh\necho "$@" > "${dir}/args"\ncat > "${dir}/asked"\nprintf '%s' "$ANSWER"\nexit "\${STATUS:-0}"\n`,
    { mode: 0o755 },
  );
  const env = (answer, status = "0") => ({
    PATH: process.env.PATH,
    MH_BIN: mh,
    ANSWER: answer,
    STATUS: status,
  });
  const asked = () => JSON.parse(readFileSync(path.join(dir, "asked"), "utf8"));
  const args = () => readFileSync(path.join(dir, "args"), "utf8").trim();
  return { dir, env, asked, args };
}

const says = (decision, reason) =>
  JSON.stringify({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: decision,
      permissionDecisionReason: reason,
    },
  });

test("a project is the nearest folder upwards with an mh.toml", (t) => {
  const { dir } = stand(t);
  mkdirSync(path.join(dir, "odd", "blueprint"), { recursive: true });
  assert.equal(harness.project(path.join(dir, "odd")), "");
  writeFileSync(path.join(dir, "odd", "mh.toml"), "");
  assert.equal(harness.project(path.join(dir, "odd")), path.join(dir, "odd"));
  assert.equal(
    harness.project(path.join(dir, "odd", "blueprint")),
    path.join(dir, "odd"),
  );
  assert.equal(harness.project(dir), "");
});

test("pi's tools are put to MathHarness under the names its hook knows", (t) => {
  const { dir, env, asked, args } = stand(t);
  harness.rule("bash", { command: "mh check" }, dir, env(""));
  assert.equal(args(), "hook pre-tool");
  assert.deepEqual(asked(), {
    tool_name: "Bash",
    tool_input: { command: "mh check" },
    cwd: dir,
  });

  harness.rule("write", { path: "@PROBLEM.md", content: "x" }, dir, env(""));
  assert.deepEqual(asked(), {
    tool_name: "Write",
    tool_input: { file_path: "PROBLEM.md", content: "x" },
    cwd: dir,
  });

  const edits = [
    { oldText: 'sha256 = "aa"', newText: 'sha256 = "bb"' },
    { oldText: "title", newText: "name" },
  ];
  harness.rule("edit", { path: "mh.toml", edits }, dir, env(""));
  assert.deepEqual(asked(), {
    tool_name: "Edit",
    tool_input: {
      file_path: "mh.toml",
      old_string: 'sha256 = "aa"\ntitle',
      new_string: 'sha256 = "bb"\nname',
    },
    cwd: dir,
  });
});

test("MathHarness's answer decides, and no answer means go on", (t) => {
  const { dir, env } = stand(t);
  const rule = (answer, status) =>
    harness.rule("bash", { command: "x" }, dir, env(answer, status));
  assert.deepEqual(rule(""), { decision: "allow", reason: "" });
  assert.deepEqual(rule("{}"), { decision: "allow", reason: "" });
  assert.deepEqual(rule(says("deny", "frozen")), {
    decision: "deny",
    reason: "frozen",
  });
  assert.deepEqual(rule(says("ask", "their word")), {
    decision: "theirs",
    reason: "their word",
  });
});

test("when MathHarness cannot be asked, that is said and nothing is allowed", (t) => {
  const { dir, env } = stand(t);
  const broken = harness.rule("bash", { command: "x" }, dir, env("not json"));
  assert.deepEqual(broken, {
    decision: "failed",
    reason: "mh hook gave an answer that cannot be read",
  });
  const failed = harness.rule("bash", { command: "x" }, dir, env("", "3"));
  assert.deepEqual(failed, {
    decision: "failed",
    reason: "mh hook ended with 3",
  });
  const missing = harness.rule("bash", { command: "x" }, dir, {
    PATH: process.env.PATH,
    MH_BIN: path.join(dir, "no-such-mh"),
  });
  assert.equal(missing.decision, "failed");
  assert.match(missing.reason, /not installed or not on the PATH/);
});

test("the brief is what MathHarness gives at the start of a session, or nothing", (t) => {
  const { dir, env, asked, args } = stand(t);
  const answer = JSON.stringify({
    hookSpecificOutput: { additionalContext: "This is `mh brief`: ..." },
  });
  assert.equal(harness.brief(dir, env(answer)), "This is `mh brief`: ...");
  assert.equal(args(), "hook session-start");
  assert.deepEqual(asked(), { source: "startup" });
  assert.equal(harness.brief(dir, env("")), "");
  assert.equal(harness.brief(dir, env("", "1")), "");
});

test("mh is found through MH_BIN, else on the PATH", () => {
  assert.equal(harness.program({ MH_BIN: "/opt/mh" }), "/opt/mh");
  assert.equal(harness.program({}), "mh");
});

test("whether the question is accepted is read from MathHarness's last line", (t) => {
  const { dir, env, args } = stand(t);
  const said = (state) => `# The question\n\nWhat is it?\n\n(${state})\n`;
  assert.equal(harness.question(dir, env(said("as accepted"))), "as accepted");
  assert.equal(args(), `-C ${dir} problem show`);
  assert.equal(
    harness.question(dir, env(said("not accepted yet"))),
    "not accepted yet",
  );
  assert.equal(harness.question(dir, env("no state here")), "");
  assert.equal(harness.question(dir, env(said("as accepted"), "2")), "");
});

test("a new mh.toml is refused when MathHarness cannot read the question's state", (t) => {
  const { dir, env } = stand(t);
  const good = env("(as accepted)\n");
  assert.equal(harness.keeps(dir, 'name = "odd"\n', good), true);
  assert.equal(harness.keeps(dir, 'name = "odd"\n', env("", "1")), false);
  assert.equal(
    harness.keeps(dir, "x", { PATH: "", MH_BIN: "/no/such/mh" }),
    false,
  );
});
