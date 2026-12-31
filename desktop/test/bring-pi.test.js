"use strict";
// Which files go into the package, with stand-ins for pi and what it needs.
// The real ones are tried by test/packed.js and tests/test_desktop.py.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { bring } = require("../bring-pi");

function put(folder, files) {
  for (const [name, text] of Object.entries(files)) {
    const file = path.join(folder, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(
      file,
      typeof text === "string" ? text : JSON.stringify(text),
    );
  }
}

test("pi, jiti and every licence go in; the rest stays out", () => {
  const top = fs.mkdtempSync(path.join(os.tmpdir(), "mf-pi-"));
  const box = "node_modules/@anthropic-ai/sandbox-runtime/";
  const pi = "node_modules/@earendil-works/pi-coding-agent/";
  put(top, {
    [pi + "package.json"]: {
      name: "@earendil-works/pi-coding-agent",
      version: "9.9.9",
      license: "MIT",
      dependencies: { jiti: "1", nested: "1" },
    },
    [pi + "dist/bundle/cli.js"]: "",
    [pi + "docs/long.md"]: "",
    // One of its own below pi, one beside it.
    [pi + "node_modules/nested/package.json"]: { name: "nested", version: "2" },
    [pi + "node_modules/nested/LICENSE.md"]: "The nested terms",
    "node_modules/jiti/package.json": { name: "jiti", version: "1" },
    "node_modules/jiti/LICENSE": "The jiti terms",
    "node_modules/other/package.json": { name: "other", version: "3" },
    [box + "package.json"]: {
      name: "@anthropic-ai/sandbox-runtime",
      version: "4",
      dependencies: { needed: "1" },
    },
    [box + "LICENSE"]: "The sandbox terms",
    [box + "dist/index.js"]: "",
    [box + "vendor/seccomp/x64/helper"]: "",
    [box + "vendor/srt-win/program.exe"]: "",
    "node_modules/needed/package.json": { name: "needed", version: "5" },
    "node_modules/needed/LICENSE": "The needed terms",
  });
  const target = path.join(top, "out");
  put(target, { "stale.js": "" });
  assert.equal(bring(top, target), "9.9.9");
  assert.deepEqual(fs.readdirSync(target).sort(), [
    "LICENSES.txt",
    "bin",
    "dist",
    "node_modules",
    "package.json",
    "start.mjs",
  ]);
  assert.deepEqual(fs.readdirSync(path.join(target, "node_modules")).sort(), [
    "@anthropic-ai",
    "jiti",
    "needed",
  ]);
  // The sandbox, without its part for Windows.
  assert.ok(fs.existsSync(path.join(target, box, "dist/index.js")));
  assert.deepEqual(fs.readdirSync(path.join(target, box, "vendor")), [
    "seccomp",
  ]);
  const terms = fs.readFileSync(path.join(target, "LICENSES.txt"), "utf8");
  for (const words of [
    "Earendil Inc.",
    "nested terms",
    "jiti terms",
    "sandbox terms",
    "needed terms",
  ])
    assert.ok(terms.includes(words), words);
  assert.ok(!terms.includes("other 3"));
  assert.ok(fs.statSync(path.join(target, "bin/pi")).mode & 0o100);
  // Something missing is an error, not a package without it.
  fs.rmSync(path.join(top, "node_modules/jiti"), { recursive: true });
  assert.throws(() => bring(top, target), /needs jiti/);
});
