"use strict";
// The Python, Math Factory and MathHarness that the package brings along (ADR
// 0027). No Electron here: tested with plain Node (test/runtime.test.js).

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { executable, find } = require("./server");

const NAMES = ["mh", "mathfactory"];

// The folder with `bin/mathfactory` in the package, or null: a checkout has
// none, and Math Factory is then looked for on the PATH.
function own(resources) {
  const folder = path.join(resources, "runtime");
  return executable(path.join(folder, "bin/mathfactory")) ? folder : null;
}

// Where Math Factory keeps its data, as local.py says it.
function dataHome(
  env = process.env,
  home = os.homedir(),
  platform = process.platform,
) {
  if (env.MF_DATA) return path.resolve(env.MF_DATA.replace(/^~(?=\/|$)/, home));
  if (platform === "darwin")
    return path.join(home, "Library/Application Support/mathfactory");
  const base = path.isAbsolute(env.XDG_DATA_HOME ?? "")
    ? env.XDG_DATA_HOME
    : path.join(home, ".local/share");
  return path.join(base, "mathfactory");
}

// An AppImage is another folder at every start. What a project's Git hook or a
// terminal finds must stay, so it is copied once for each version. The version
// before is kept: something may still run on it.
function settle(folder, data) {
  const id = fs
    .readFileSync(path.join(folder, "VERSION"), "utf8")
    .split("\n")[1];
  if (!/^[0-9a-f]{64}$/.test(id)) throw new Error("The package is damaged");
  const all = path.join(data, "runtime");
  const place = path.join(all, id.slice(0, 16));
  const current = path.join(all, "current");
  fs.mkdirSync(all, { recursive: true, mode: 0o700 });
  let before = null;
  try {
    before = fs.readlinkSync(current);
  } catch {
    // The first start.
  }
  if (!fs.existsSync(place)) {
    const part = fs.mkdtempSync(path.join(all, "part-"));
    try {
      fs.cpSync(folder, part, { recursive: true, verbatimSymlinks: true });
      fs.chmodSync(part, 0o700);
      fs.renameSync(part, place);
    } catch (e) {
      fs.rmSync(part, { recursive: true, force: true });
      throw e;
    }
  }
  if (before !== path.basename(place)) {
    const next = path.join(all, "next");
    fs.rmSync(next, { force: true });
    fs.symlinkSync(path.basename(place), next);
    fs.renameSync(next, current);
    const kept = ["current", path.basename(place), before];
    for (const name of fs.readdirSync(all))
      if (!kept.includes(name))
        fs.rmSync(path.join(all, name), { recursive: true, force: true });
  }
  return { folder: place, lasting: current };
}

// The two commands for the terminal: links in ~/.local/bin. One that is there
// already, from uv or from anywhere else, is never replaced.
const linkOf = (name, home) => path.join(home, ".local/bin", name);
function pointsTo(link) {
  try {
    return fs.readlinkSync(link);
  } catch {
    return null;
  }
}
function there(file) {
  try {
    fs.lstatSync(file);
    return true;
  } catch {
    return false;
  }
}

function terminal(
  lasting,
  env = process.env,
  home = os.homedir(),
  look = find,
) {
  const commands = NAMES.map((name) => {
    const link = linkOf(name, home);
    const target = path.join(lasting, "bin", name);
    if (pointsTo(link) === target) return { name, state: "ours", at: link };
    if (there(link)) return { name, state: "other", at: link };
    const at = look(name, env, home);
    return at && !at.startsWith(lasting + path.sep)
      ? { name, state: "other", at }
      : { name, state: "none", at: link };
  });
  const folder = path.join(home, ".local/bin");
  const found = (env.PATH ?? "").split(path.delimiter).includes(folder);
  return { commands, folder, found };
}

function forTerminal(
  lasting,
  env = process.env,
  home = os.homedir(),
  look = find,
) {
  for (const { name, state, at } of terminal(lasting, env, home, look).commands)
    if (state === "none") {
      fs.mkdirSync(path.dirname(at), { recursive: true });
      fs.symlinkSync(path.join(lasting, "bin", name), at);
    }
  return terminal(lasting, env, home, look);
}

module.exports = { dataHome, forTerminal, own, settle, terminal };
