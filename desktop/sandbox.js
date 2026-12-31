"use strict";
// What the sandbox around the Partner's programs still needs from a Linux
// system (ADR 0026, ADR 0027), and the lines that put it there. The person
// reads those lines first; the system asks for the administrator's password.
// No Electron here: tested with plain Node (test/sandbox.test.js).

const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const PROGRAMS = { bwrap: "bubblewrap", socat: "socat", rg: "ripgrep" };
const MANAGERS = [
  [
    "apt-get",
    (names) =>
      `apt-get update\nDEBIAN_FRONTEND=noninteractive apt-get install -y ${names}`,
  ],
  ["dnf", (names) => `dnf install -y ${names}`],
  ["pacman", (names) => `pacman -S --noconfirm --needed ${names}`],
  ["zypper", (names) => `zypper --non-interactive install ${names}`],
];
const RESTRICTS = "/proc/sys/kernel/apparmor_restrict_unprivileged_userns";
const EXCEPTION = "/etc/apparmor.d/mathfactory-sandbox";
const SYSTEM = ["/usr/bin", "/bin", "/usr/sbin", "/sbin"];

const here = {
  platform: process.platform,
  has: (name) => SYSTEM.some((f) => fs.existsSync(path.join(f, name))),
  exists: (file) => fs.existsSync(file),
  read: (file) => {
    try {
      return fs.readFileSync(file, "utf8").trim();
    } catch {
      return "";
    }
  },
};

const exception = () =>
  fs
    .readFileSync(path.join(__dirname, "ubuntu-sandbox.sh"), "utf8")
    .split("\n")
    .filter((line) => !line.startsWith("#"))
    .join("\n")
    .trim();

// { packages, exception, lines, button }, or null when there is nothing this
// program could do: not Linux, or everything is there.
function plan(system = here) {
  if (system.platform !== "linux") return null;
  const packages = Object.entries(PROGRAMS)
    .filter(([program]) => !system.has(program))
    .map(([, name]) => name);
  const restricted =
    system.read(RESTRICTS) === "1" && !system.exists(EXCEPTION);
  if (!packages.length && !restricted) return null;
  const manager = MANAGERS.find(([name]) => system.has(name));
  if (packages.length && !manager)
    return { packages, exception: restricted, lines: "", button: false };
  const lines = ["set -e"];
  if (packages.length) lines.push(manager[1](packages.join(" ")));
  if (restricted) lines.push(exception().replace(/^set -e\n/, ""));
  return {
    packages,
    exception: restricted,
    lines: lines.join("\n"),
    button: system.has("pkexec"),
  };
}

// Runs the lines of the plan as the administrator. Never takes any from outside.
function setUp(system = here, start = spawn) {
  const wanted = plan(system);
  if (!wanted) return Promise.resolve({ done: true, said: "" });
  if (!wanted.button || !wanted.lines)
    return Promise.resolve({
      done: false,
      said: "This system has no way to ask for the administrator's password in a window. Run the lines in a terminal, with sudo.",
    });
  return new Promise((resolve) => {
    const child = start("pkexec", ["/bin/sh", "-c", wanted.lines], {
      cwd: "/",
      stdio: ["ignore", "pipe", "pipe"],
    });
    let said = "";
    const hear = (part) => (said = (said + part).slice(-2000));
    child.stdout.on("data", hear);
    child.stderr.on("data", hear);
    child.on("error", (e) => resolve({ done: false, said: e.message }));
    child.on("close", (code) => {
      if (code === 0) return resolve({ done: true, said: "" });
      // pkexec: 126 when the person closes the question, 127 when refused.
      if (code === 126 || code === 127)
        return resolve({
          done: false,
          said: "The administrator's password was not given. Nothing was changed.",
        });
      resolve({
        done: false,
        said:
          "It did not work: " +
          (said.trim().split("\n").slice(-3).join(" · ") || `exit ${code}`),
      });
    });
  });
}

module.exports = { plan, setUp };
