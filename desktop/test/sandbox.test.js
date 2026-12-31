"use strict";
// What the sandbox needs from the system: only the lines, nothing is installed.

const test = require("node:test");
const assert = require("node:assert/strict");
const { EventEmitter } = require("node:events");
const fs = require("node:fs");
const path = require("node:path");
const { plan, setUp } = require("../sandbox");

const system = (programs, more = {}) => ({
  platform: "linux",
  has: (name) => programs.includes(name),
  exists: () => false,
  read: () => "0",
  ...more,
});
const ALL = ["bwrap", "socat", "rg", "apt-get", "pkexec"];

test("nothing to do, or nothing this program can do", () => {
  assert.equal(plan(system(ALL)), null);
  assert.equal(plan({ ...system([]), platform: "darwin" }), null);
  // The exception was made before.
  const made = system(ALL, { read: () => "1", exists: () => true });
  assert.equal(plan(made), null);
});

test("only what is missing is installed, with the system's own packages", () => {
  const found = plan(system(["socat", "apt-get", "pkexec"]));
  assert.deepEqual(found.packages, ["bubblewrap", "ripgrep"]);
  assert.match(found.lines, /apt-get install -y bubblewrap ripgrep$/);
  assert.doesNotMatch(found.lines, /apparmor/);
  assert.ok(found.button);
  assert.match(plan(system(["dnf"])).lines, /^set -e\ndnf install -y bubble/);
  assert.equal(plan(system(["dnf"])).button, false);
  // An unknown system: the names, and no guess.
  const unknown = plan(system(["pkexec"]));
  assert.deepEqual([unknown.lines, unknown.button], ["", false]);
  assert.equal(unknown.packages.length, 3);
});

test("Ubuntu's exception, only where it is needed, as the guide has it", () => {
  const found = plan(system(ALL, { read: () => "1" }));
  assert.deepEqual([found.packages, found.exception], [[], true]);
  assert.doesNotMatch(found.lines, /install -y/);
  const guide = fs.readFileSync(
    path.join(__dirname, "../../docs/guide/install-details.md"),
    "utf8",
  );
  const profiles = found.lines.match(/^(abi|profile) .*$/gm);
  assert.equal(profiles.length, 3);
  for (const line of profiles) assert.ok(guide.includes(line), line);
});

// A stand-in for pkexec: how it ends, and what it was asked to run.
function pkexec(code, words = "") {
  const calls = [];
  const start = (command, args) => {
    calls.push([command, ...args]);
    const child = new EventEmitter();
    child.stdout = new EventEmitter();
    child.stderr = new EventEmitter();
    setImmediate(() => {
      child.stderr.emit("data", words);
      child.emit("close", code);
    });
    return child;
  };
  return { calls, start };
}

test("the lines shown are the lines run, and a refusal is said", async () => {
  const here = system(["apt-get", "pkexec"]);
  const good = pkexec(0);
  assert.deepEqual(await setUp(here, good.start), { done: true, said: "" });
  assert.deepEqual(good.calls, [["pkexec", "/bin/sh", "-c", plan(here).lines]]);
  for (const code of [126, 127]) {
    const refused = await setUp(here, pkexec(code).start);
    assert.equal(refused.done, false);
    assert.match(refused.said, /Nothing was changed/);
  }
  const failed = await setUp(here, pkexec(100, "a\nno such package\n").start);
  assert.match(failed.said, /no such package/);
});

test("without the system's question nothing is run", async () => {
  const none = pkexec(0);
  const said = await setUp(system(["dnf"]), none.start);
  assert.equal(said.done, false);
  assert.deepEqual(none.calls, []);
});
