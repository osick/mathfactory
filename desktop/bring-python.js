"use strict";
// Put Python, Math Factory and MathHarness into the window's package (ADR
// 0027), so that nothing else has to be installed. Run by `npm run dist:*`.
//
//   node bring-python.js [x64] [arm64]     writes desktop/runtime/<arch>/
//
//   bin/mathfactory, bin/mh    the two commands
//   lib/python/                Python with the packages of uv.lock
//   VERSION                    what is in it, and a digest of it
//
// Python is the build of python-build-standalone that uv uses too; its version
// and digests are in python.json. Every package is installed by its digest.
// Needs uv, curl and tar. Only `bin` is ever put on a PATH: this Python is not
// the person's.

const { execFileSync } = require("node:child_process");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const top = path.resolve(__dirname, "..");
const WANTED = JSON.parse(
  fs.readFileSync(path.join(__dirname, "python.json"), "utf8"),
);
const LIBRARY = "lib/python" + WANTED.python.split(".").slice(0, 2).join(".");

// Not used by the two commands: Tcl/Tk, the tests, pip, headers, manuals.
const LEFT_OUT = [
  "include",
  "share",
  "lib/pkgconfig",
  ...["test", "idlelib", "tkinter", "turtledemo", "ensurepip", "turtle.py"].map(
    (name) => path.join(LIBRARY, name),
  ),
];
const LEFT_OUT_BY_NAME = [
  ["lib", /^(tcl|tk|itcl|thread|libtcl|libtk)/i],
  [path.join(LIBRARY, "lib-dynload"), /^_tkinter/],
  [LIBRARY, /^config-/],
  [path.join(LIBRARY, "site-packages"), /^pip(-|$)/],
];

// -I: neither the folder it is started in nor the person's own Python settings
// and packages have a say. It is found through links too.
const program = (name, module) => `#!/bin/sh
# ${name}, on the Python beside it (ADR 0027).
here=$(dirname "$(readlink -f "$0")")
# The other command is beside it, for when the PATH has none.
export PATH="\${PATH:-/usr/bin:/bin}:$here"
exec "$here/../lib/python/bin/python3" -I -B -m ${module} "$@"
`;

const run = (command, args, more = {}) =>
  execFileSync(command, args, {
    cwd: top,
    stdio: ["ignore", "ignore", "inherit"],
    ...more,
  });
const digest = (data) => createHash("sha256").update(data).digest("hex");

function files(folder, inside = "") {
  return fs
    .readdirSync(path.join(folder, inside), { withFileTypes: true })
    .flatMap((entry) => {
      const name = path.join(inside, entry.name);
      return entry.isDirectory() ? files(folder, name) : [name];
    })
    .sort();
}

// One digest for all of it: its names, and what is in each.
function sealed(folder) {
  const all = createHash("sha256");
  for (const name of files(folder)) {
    const file = path.join(folder, name);
    const what = fs.lstatSync(file).isSymbolicLink()
      ? fs.readlinkSync(file)
      : fs.readFileSync(file);
    all.update(name + "\0" + digest(what) + "\n");
  }
  return all.digest("hex");
}

function python(system, arch, work) {
  const file = WANTED.files[`${system}-${arch}`];
  if (!file) throw new Error(`There is no Python for ${system}-${arch}`);
  const name = `cpython-${WANTED.python}+${WANTED.release}-${file.name}-install_only_stripped.tar.gz`;
  const kept = path.join(__dirname, "node_modules/.cache/mathfactory", name);
  if (!fs.existsSync(kept)) {
    fs.mkdirSync(path.dirname(kept), { recursive: true });
    const from = `https://github.com/astral-sh/python-build-standalone/releases/download/${WANTED.release}/${encodeURIComponent(name)}`;
    run("curl", ["-fsSL", "--retry", "3", "-o", kept + ".part", from]);
    fs.renameSync(kept + ".part", kept);
  }
  if (digest(fs.readFileSync(kept)) !== file.sha256) {
    fs.rmSync(kept);
    throw new Error(`${name} is not the file named in python.json`);
  }
  const into = path.join(work, `${system}-${arch}`);
  fs.mkdirSync(into);
  run("tar", ["-xzf", kept, "-C", into]);
  return { folder: path.join(into, "python"), platform: file.name };
}

function trim(folder) {
  for (const name of LEFT_OUT)
    fs.rmSync(path.join(folder, name), { recursive: true, force: true });
  for (const [place, what] of LEFT_OUT_BY_NAME)
    for (const name of fs.readdirSync(path.join(folder, place)))
      if (what.test(name))
        fs.rmSync(path.join(folder, place, name), {
          recursive: true,
          force: true,
        });
  // One program, by one name, and no link: electron-builder copies files.
  const bin = path.join(folder, "bin");
  const real = fs.realpathSync(path.join(bin, "python3"));
  fs.renameSync(real, path.join(folder, "python3"));
  fs.rmSync(bin, { recursive: true });
  fs.mkdirSync(bin);
  fs.renameSync(path.join(folder, "python3"), path.join(bin, "python3"));
}

function licences(library) {
  const packages = path.join(library, "site-packages");
  const texts = fs
    .readdirSync(packages)
    .filter((name) => name.endsWith(".dist-info"))
    .sort()
    .map((name) => {
      const folder = path.join(packages, name);
      const own = files(folder).filter((f) =>
        /^(licen[cs]e|copying|notice|authors)/i.test(path.basename(f)),
      );
      const about = fs.readFileSync(path.join(folder, "METADATA"), "utf8");
      const named =
        /^License(?:-Expression)?: (.+)$/m.exec(about)?.[1] ?? "see below";
      const text = own.map((f) =>
        fs.readFileSync(path.join(folder, f), "utf8"),
      );
      return `${name.replace(/\.dist-info$/, "").replace("-", " ")} (${named})\n\n${
        text.join("\n").trim() ||
        "The package names this licence and has no text of it."
      }\n`;
    });
  const own = fs.readFileSync(path.join(library, "LICENSE.txt"), "utf8");
  const first = `Python ${WANTED.python}, built by https://github.com/astral-sh/python-build-standalone,
which lists the libraries built into it and their licences.\n\n${own.trim()}\n`;
  return [first, ...texts].join("\n" + "-".repeat(72) + "\n\n");
}

function bring(system, archs, target = path.join(__dirname, "runtime")) {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "mf-python-"));
  try {
    const list = path.join(work, "requirements.txt");
    run("uv", [
      ...["export", "--quiet", "--locked", "--no-dev", "--no-emit-project"],
      ...["--output-file", list],
    ]);
    const mh = WANTED.mathharness;
    fs.appendFileSync(
      list,
      `mathharness==${mh.version} --hash=sha256:${mh.sha256}\n`,
    );
    run("uv", ["build", "--quiet", "--wheel", "--out-dir", work]);
    const wheel = fs.readdirSync(work).find((f) => f.endsWith(".whl"));
    const all = archs.map((arch) => ({ arch, ...python(system, arch, work) }));
    // The Python for this computer also prepares the one for the other kind.
    const own = all.find(({ arch }) => arch === process.arch);
    if (!own || system !== process.platform)
      throw new Error("Include this computer's own kind");
    for (const { folder } of all) trim(folder);
    for (const { arch, folder, platform } of all) {
      const packages = path.join(folder, LIBRARY, "site-packages");
      const install = [
        ...["pip", "install", "--quiet", "--no-config", "--target", packages],
        ...["--python", path.join(own.folder, "bin/python3")],
        ...["--python-platform", platform, "--only-binary", ":all:"],
        ...["--link-mode", "copy"],
      ];
      run("uv", [...install, "--require-hashes", "-r", list]);
      run("uv", [...install, "--no-deps", path.join(work, wheel)]);
      // The scripts in it name the folder it was made in.
      fs.rmSync(path.join(packages, "bin"), { recursive: true, force: true });
      fs.rmSync(path.join(packages, ".lock"), { force: true });
    }
    for (const { arch, folder } of all) {
      const place = path.join(target, arch);
      fs.rmSync(place, { recursive: true, force: true });
      fs.mkdirSync(path.join(place, "bin"), { recursive: true });
      fs.mkdirSync(path.join(place, "lib"));
      fs.cpSync(folder, path.join(place, "lib/python"), {
        recursive: true,
        verbatimSymlinks: true,
      });
      const library = path.join(place, "lib/python", LIBRARY);
      // Read beforehand, because nobody can write into an installed package.
      run(path.join(own.folder, "bin/python3"), [
        ...["-I", "-m", "compileall", "-q", "-j", "0"],
        ...["--invalidation-mode", "unchecked-hash"],
        ...["-s", path.join(place, "lib/python"), library],
      ]);
      const write = (name, text, mode = 0o644) =>
        fs.writeFileSync(path.join(place, name), text, { mode });
      write("bin/mathfactory", program("mathfactory", "mathfactory"), 0o755);
      write("bin/mh", program("mh", "mathharness"), 0o755);
      write("LICENSES.txt", licences(library));
      write(
        "VERSION",
        `Python ${WANTED.python}, MathHarness ${mh.version}, ${wheel.split("-").slice(0, 2).join(" ")}\n${sealed(place)}\n`,
      );
    }
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
}

module.exports = { licences, program, sealed };

if (require.main === module) {
  const archs = process.argv.slice(2);
  bring(process.platform, archs.length ? archs : [process.arch]);
  console.log("Python, Math Factory and MathHarness are in desktop/runtime");
}
