"use strict";
// The pi in the package just built, on the package's own Electron: it starts
// without a Node on the PATH and loads an extension of pi.math. No model is
// asked. Run by window.yml after electron-builder.

const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const server = require("../server");

const dist = path.join(__dirname, "../dist");
const mac = process.arch === "arm64" ? "mac-arm64" : "mac";
const [resources, electron] =
  process.platform === "darwin"
    ? ["Contents/Resources", "Contents/MacOS/Math Factory"].map((p) =>
        path.join(dist, mac, "Math Factory.app", p),
      )
    : ["resources", "mathfactory-window"].map((p) =>
        path.join(dist, "linux-unpacked", p),
      );

const given = server.pi(resources, electron);
assert.ok(given.MF_WINDOW_PI, "the package has no pi");
const home = fs.mkdtempSync(path.join(os.tmpdir(), "mf-packed-"));
const env = { ...given, PATH: "/usr/bin:/bin", HOME: home, PI_OFFLINE: "1" };
const run = (args, input) =>
  spawnSync(given.MF_WINDOW_PI, args, {
    cwd: home,
    env,
    input,
    encoding: "utf8",
    timeout: 60000,
  });

const wanted = require("../../pi-math/package-lock.json").packages[
  "node_modules/@earendil-works/pi-coding-agent"
].version;
assert.equal(run(["--version"]).stdout.trim(), wanted);

const extension = path.join(__dirname, "../../pi-math/extensions/signin.ts");
const asked = run(
  ["--mode", "rpc", "--no-extensions", "-e", extension, "--no-session"],
  '{"id":"1","type":"get_commands"}\n',
);
assert.match(asked.stdout, /"signin-providers"/, asked.stderr);
assert.ok(fs.existsSync(path.join(resources, "pi/LICENSES.txt")));
// The sandbox is in the package too, and loads there. On macOS it needs nothing
// more; on Linux the system's part may be missing on this computer.
const check = path.join(__dirname, "../../pi-math/lib/fence-check.mjs");
const tried = spawnSync(electron, [check, given.MF_WINDOW_PI], {
  cwd: home,
  env: { ...env, ELECTRON_RUN_AS_NODE: "1" },
  encoding: "utf8",
  timeout: 60000,
});
const fence = JSON.parse(tried.stdout);
if (process.platform === "darwin") assert.ok(fence.up, fence.why);
assert.ok(!/npm install/.test(fence.why), fence.why);
// Python and the two commands (ADR 0027): whole, and without a Python on the PATH.
const { sealed } = require("../bring-python");
const own = path.join(resources, "runtime");
const [what, digest] = fs
  .readFileSync(path.join(own, "VERSION"), "utf8")
  .split("\n");
const bare = path.join(home, "whole");
fs.cpSync(own, bare, { recursive: true, verbatimSymlinks: true });
fs.rmSync(path.join(bare, "VERSION"));
assert.equal(sealed(bare), digest);
const says = (name, ...args) =>
  spawnSync(path.join(own, "bin", name), args, {
    cwd: home,
    env: { HOME: home, PATH: "/usr/bin:/bin" },
    encoding: "utf8",
    timeout: 60000,
  }).stdout;
assert.equal(
  says("mh", "--version").trim(),
  `mathharness ${require("../python.json").mathharness.version}`,
);
assert.match(says("mathfactory", "doctor"), /ok +MathHarness/);
assert.ok(fs.existsSync(path.join(own, "LICENSES.txt")));
fs.rmSync(home, { recursive: true, force: true });
console.log(`The package brings ${what}.`);
console.log(`The package brings pi ${wanted}; it runs and loads pi.math.`);
