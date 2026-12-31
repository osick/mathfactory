"use strict";
// Start `mathfactory open` and read its private link. No Electron here, so
// that this part is tested with plain Node (test/server.test.js).

const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

// Folders a desktop session often lacks on its PATH, where uv, pip and
// Homebrew put commands.
function extraFolders(home = os.homedir()) {
  return [
    path.join(home, ".local", "bin"),
    "/opt/homebrew/bin",
    "/usr/local/bin",
  ];
}

// The PATH for Math Factory: the session's, then the usual install folders.
// MathHarness (mh) is looked up on it as well.
function searchPath(env = process.env, home = os.homedir()) {
  const parts = (env.PATH || "").split(path.delimiter).filter(Boolean);
  for (const folder of extraFolders(home))
    if (!parts.includes(folder)) parts.push(folder);
  return parts.join(path.delimiter);
}

function executable(file) {
  try {
    fs.accessSync(file, fs.constants.X_OK);
    return fs.statSync(file).isFile();
  } catch {
    return false;
  }
}

// A program on the search path, or null.
function find(name, env = process.env, home = os.homedir()) {
  for (const folder of searchPath(env, home).split(path.delimiter)) {
    const file = path.join(folder, name);
    if (executable(file)) return file;
  }
  return null;
}

// The command to start: MF_COMMAND if set (an absolute path), else the one that
// the package brings along, else `mathfactory` on the search path. Null when
// there is none.
function command(env = process.env, home = os.homedir(), own = null) {
  if (env.MF_COMMAND)
    return path.isAbsolute(env.MF_COMMAND) && executable(env.MF_COMMAND)
      ? env.MF_COMMAND
      : null;
  if (own) return path.join(own, "bin", "mathfactory");
  return find("mathfactory", env, home);
}

// What Math Factory is started with: its own `mh` before any other, so that the
// two versions are those that were tested together.
function around(own, env = process.env, home = os.homedir()) {
  const all = searchPath(env, home);
  return own ? { PATH: [path.join(own, "bin"), all].join(path.delimiter) } : {};
}

// What "Open in editor" does with a file of a project: VS Code at that file
// when `code` is installed, else the file shown in its folder. Only for a file
// the server lists for that project (its /files answer); null otherwise.
function editorTarget(listing, relative, editor) {
  if (typeof relative !== "string" || !relative || relative.includes("\0"))
    return null;
  if (
    !listing ||
    typeof listing.root !== "string" ||
    !path.isAbsolute(listing.root)
  )
    return null;
  if (
    !Array.isArray(listing.files) ||
    !listing.files.some((f) => f.path === relative)
  )
    return null;
  const file = path.resolve(listing.root, relative);
  if (!file.startsWith(path.resolve(listing.root) + path.sep)) return null;
  return editor
    ? { command: editor.command, args: editor.args(file) }
    : { reveal: file };
}

// The editors Settings may name (ADR 0019), each with its fixed arguments.
// "auto" is VS Code; anything else, or an editor not installed, shows the
// file in its folder.
const EDITORS = {
  code: (file) => ["-g", file],
  codium: (file) => ["-g", file],
  zed: (file) => [file],
  subl: (file) => [file],
};

function editorFor(choice, findProgram = find) {
  const name = choice == null || choice === "auto" ? "code" : choice;
  if (!Object.hasOwn(EDITORS, name)) return null;
  const command = findProgram(name);
  return command ? { command, args: EDITORS[name] } : null;
}

function args(settings = {}) {
  const list = ["open", "--no-browser"];
  if (settings.partner) list.push("--partner");
  if (settings.mh) list.push("--mh", settings.mh);
  return list;
}

// What `mathfactory open` tells the window (see src/mathfactory/window.py):
// options, then `--`, then the project folders. Electron and Chromium add
// switches of their own, which are left alone. Only absolute folders count.
function given(argv) {
  const end = argv.indexOf("--");
  const options = end < 0 ? argv : argv.slice(0, end);
  const mh = options.find((a) => a.startsWith("--mh="))?.slice(5) || null;
  return {
    partner: options.includes("--partner"),
    mh: mh && path.isAbsolute(mh) ? mh : null,
    folders:
      end < 0
        ? []
        : argv
            .slice(end + 1)
            .filter((f) => typeof f === "string" && path.isAbsolute(f)),
  };
}

// What `mathfactory doctor` says, for the window to show when something is
// missing. Null when it does not run.
function doctor(file, options = {}) {
  return new Promise((resolve) => {
    if (!file) return resolve(null);
    const child = spawn(file, ["doctor"], {
      cwd: os.homedir(),
      env: { ...process.env, PATH: searchPath(), ...(options.env || {}) },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let out = "";
    const timer = setTimeout(
      () => child.kill("SIGKILL"),
      options.timeout ?? 30000,
    );
    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (chunk) => (out = (out + chunk).slice(0, 20000)));
    child.on("error", () => {
      clearTimeout(timer);
      resolve(null);
    });
    child.on("exit", () => {
      clearTimeout(timer);
      resolve(out.trim() || null);
    });
  });
}

// The pi that the window's package brings along (ADR 0025), as `mathfactory`
// is told of it: the program, and this Electron, which runs it on its own Node.
// Empty when the folder has none: then Math Factory looks on the PATH.
function pi(folder, electron = process.execPath) {
  const program = path.join(folder, "pi", "bin", "pi");
  return executable(program)
    ? { MF_WINDOW_PI: program, MF_WINDOW_NODE: electron }
    : {};
}

// The private link as `mathfactory open` prints it: loopback, port, token.
const LINK = /^http:\/\/127\.0\.0\.1:(\d{2,5})\/#([A-Za-z0-9_-]{20,})$/;

function parseLink(line) {
  const match = LINK.exec(line.trim());
  if (!match) return null;
  return {
    link: match[0],
    origin: "http://127.0.0.1:" + match[1],
    token: match[2],
  };
}

// Start the server and wait for its link. Rejects with what it printed when it
// stops first or prints nothing within the limit.
function start(file, list, options = {}) {
  const limit = options.timeout ?? 60000;
  const child = spawn(file, list, {
    cwd: options.cwd ?? os.homedir(),
    env: { ...process.env, PATH: searchPath(), ...(options.env || {}) },
    stdio: ["ignore", "pipe", "pipe"],
  });
  return new Promise((resolve, reject) => {
    let out = "";
    let err = "";
    let done = false;
    const finish = (fn, value) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      fn(value);
    };
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
      finish(reject, new Error("Math Factory did not start in time.\n" + err));
    }, limit);
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", (chunk) => {
      out += chunk;
      for (const line of out.split("\n")) {
        const found = parseLink(line);
        if (found) return finish(resolve, { child, ...found });
      }
    });
    child.stderr.on("data", (chunk) => {
      if (process.env.MF_DESKTOP_TRACE) process.stderr.write(chunk);
      // Keep the end: it holds the reason.
      err = (err + chunk).slice(-4000);
    });
    child.on("error", (e) => finish(reject, e));
    child.on("exit", (code) =>
      finish(
        reject,
        new Error(
          (err.trim() || out.trim() || "Math Factory stopped.") +
            (code ? ` (exit ${code})` : ""),
        ),
      ),
    );
  });
}

// Stop the server: Ctrl+C first, so it closes its records, then for good.
function stop(child, grace = 3000) {
  if (!child || child.exitCode !== null || child.signalCode !== null)
    return Promise.resolve();
  return new Promise((resolve) => {
    const timer = setTimeout(() => child.kill("SIGKILL"), grace);
    child.once("exit", () => {
      clearTimeout(timer);
      resolve();
    });
    child.kill("SIGINT");
  });
}

module.exports = {
  args,
  around,
  command,
  doctor,
  given,
  editorFor,
  editorTarget,
  executable,
  find,
  parseLink,
  pi,
  searchPath,
  start,
  stop,
};
