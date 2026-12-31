"use strict";
// Put pi, the agent program, into the window's package (ADR 0025): the part of
// it that runs, unchanged, with the licences of what is in it. Run by `npm run
// dist:*`, and once for `npm start`, after `npm ci --prefix pi-math`.
//
//   node bring-pi.js [folder of pi-math]   writes desktop/pi/

const fs = require("node:fs");
const path = require("node:path");

const NAME = "@earendil-works/pi-coding-agent";
// The sandbox around what pi runs (ADR 0026). pi.math finds it beside pi.
const SANDBOX = "@anthropic-ai/sandbox-runtime";
// Electron runs pi on its own Node when this is set. Programs that pi starts
// must not inherit it: one of them could be an Electron application.
const START = `delete process.env.ELECTRON_RUN_AS_NODE;
await import("./dist/bundle/cli.js");
`;
const PROGRAM = `#!/bin/sh
ELECTRON_RUN_AS_NODE=1 exec "$MF_WINDOW_NODE" "$(dirname "$0")/../start.mjs" "$@"
`;

const read = (file) => JSON.parse(fs.readFileSync(file, "utf8"));

// The folder of a package, as Node finds it from the one that needs it.
function locate(name, from, top) {
  for (let folder = from; ; folder = path.dirname(folder)) {
    const found = path.join(folder, "node_modules", name);
    if (fs.existsSync(path.join(found, "package.json"))) return found;
    if (folder === top || folder === path.dirname(folder)) return null;
  }
}

// A package and everything it depends on. An optional one may be missing.
function packages(top, name) {
  const seen = new Map();
  const visit = (folder) => {
    if (seen.has(folder)) return;
    const about = read(path.join(folder, "package.json"));
    seen.set(folder, about);
    for (const name of Object.keys(about.dependencies ?? {})) {
      const found = locate(name, folder, top);
      if (!found) throw new Error(`${about.name} needs ${name}: npm ci`);
      visit(found);
    }
  };
  const first = locate(name, top, top);
  if (!first) throw new Error(`${name} is not there: npm ci --prefix pi-math`);
  visit(first);
  return [...seen].map(([folder, about]) => ({ folder, about }));
}

function licences(all) {
  const texts = all.map(({ folder, about }) => {
    const file = fs
      .readdirSync(folder)
      .filter((f) => /^(licen[cs]e|copying|notice)/i.test(f))
      .sort();
    const own = about.name.startsWith("@earendil-works/");
    // pi's own packages come without the text; it is the one of their source.
    const text = own
      ? fs.readFileSync(path.join(__dirname, "licenses/pi.txt"), "utf8")
      : file.map((f) => fs.readFileSync(path.join(folder, f), "utf8")).join("");
    const where = about.repository?.url ?? about.repository ?? "";
    const none = `The package names this licence and has no text of it. ${where}`;
    return `${about.name} ${about.version} (${about.license ?? "see below"})\n\n${
      text.trim() || none.trim()
    }\n`;
  });
  return texts.sort().join("\n" + "-".repeat(72) + "\n\n");
}

function bring(top, target) {
  const all = packages(top, NAME);
  const sandbox = packages(top, SANDBOX);
  const pi = all[0].folder;
  const jiti = all.find(({ about }) => about.name === "jiti").folder;
  fs.rmSync(target, { recursive: true, force: true });
  fs.mkdirSync(path.join(target, "bin"), { recursive: true });
  const copy = (from, to) => fs.cpSync(from, to, { recursive: true });
  copy(path.join(pi, "dist/bundle"), path.join(target, "dist/bundle"));
  copy(path.join(pi, "package.json"), path.join(target, "package.json"));
  copy(jiti, path.join(target, "node_modules/jiti"));
  for (const { folder, about } of sandbox) {
    // Each once and side by side, so none may be there in two versions.
    const to = path.join(target, "node_modules", about.name);
    if (fs.existsSync(to)) throw new Error(`${about.name} is there twice`);
    copy(folder, to);
    fs.rmSync(path.join(to, "node_modules"), { recursive: true, force: true });
  }
  // The part for Windows: the window is not made for it.
  fs.rmSync(path.join(target, "node_modules", SANDBOX, "vendor/srt-win"), {
    recursive: true,
    force: true,
  });
  const both = [...all, ...sandbox].filter(
    ({ folder }, i, list) => list.findIndex((p) => p.folder === folder) === i,
  );
  fs.writeFileSync(path.join(target, "LICENSES.txt"), licences(both));
  fs.writeFileSync(path.join(target, "start.mjs"), START);
  fs.writeFileSync(path.join(target, "bin/pi"), PROGRAM, { mode: 0o755 });
  return all[0].about.version;
}

module.exports = { bring };

if (require.main === module) {
  const top = path.resolve(
    process.argv[2] ?? path.join(__dirname, "../pi-math"),
  );
  const version = bring(top, path.join(__dirname, "pi"));
  console.log(`pi ${version} is in desktop/pi`);
}
