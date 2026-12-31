// The fence around what the agent runs (ADR 0026): each command goes through Anthropic's sandbox-runtime, which
// asks the operating system to keep it in (bubblewrap on Linux, Seatbelt on macOS). Inside, a command reads the
// project and the programs it needs, writes in the project and in a scratch folder, and reaches no network.
//
// The fence is up only after a trial has shown that it holds. pi itself, and what pi reads and writes with its own
// tools, is outside: gate.js decides there.

import { spawn, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import {
  existsSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  readlinkSync,
  realpathSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const NAME = "@anthropic-ai/sandbox-runtime";
/** The one version that was tried. Its settings may change with the next: it is a research preview. */
export const VERSION = "0.0.84";
/** Further folders to read, separated like PATH. Set by the window for Lean's packages, never by the project. */
export const READ = "PI_MATH_READ";

const PROGRAMS = ["mh", "mathharness", "python3", "python", "lake", "lean"];
PROGRAMS.push("elan", "git", "uv", "bash");
/** Where people's own files are. A folder named here is hidden, except what is allowed below it. */
const HIDDEN = ["/home", "/Users", "/root", "/mnt", "/media", "/Volumes"];
HIDDEN.push("/tmp", "/var/tmp", "/private/tmp", "/private/var/tmp");
HIDDEN.push("/var/folders", "/private/var/folders", "/run/user");
/** Variables a command gets. Everything else stays out, keys above all. */
const VARIABLES =
  /^(PATH|LANG|LANGUAGE|LC_\w+|TERM|COLORTERM|TZ|USER|LOGNAME|SHELL|MH_HEADLESS|GIT_CEILING_DIRECTORIES|LEAN_NUM_THREADS|OMP_NUM_THREADS|VIRTUAL_ENV|CONDA_PREFIX)$/;
/** What holds the project's rules. Its records are written by a plain `mh` command only. */
const FROZEN = ["mh.toml", "PROBLEM.md", ".pi", ".agents"];
/** The same in `.claude`, by name: sandbox-runtime closes two folders in it itself, and cannot in a closed one. */
const CLAUDE = ["skills", "hooks", "settings.json", "settings.local.json"];
const ITSELF = new Set(["commands", "agents"]);

const real = (file) => {
  try {
    return file && realpathSync(file);
  } catch {
    return "";
  }
};
const within = (folder, file) => {
  const rel = path.relative(folder, file);
  return (
    rel === "" ||
    (rel !== ".." && !rel.startsWith(`..${path.sep}`) && !path.isAbsolute(rel))
  );
};

/** The folder of sandbox-runtime: beside this package, or beside the pi that runs. "" when it is not there. */
export function locate(program = process.argv[1] ?? "") {
  const starts = [path.dirname(fileURLToPath(import.meta.url))];
  if (program) starts.push(path.dirname(real(program) || program));
  for (const start of starts)
    for (let folder = start; ; folder = path.dirname(folder)) {
      const found = path.join(folder, "node_modules", NAME);
      if (existsSync(path.join(found, "package.json"))) return found;
      if (folder === path.dirname(folder)) break;
    }
  return "";
}

/** The first program of this name on the PATH, as it is named there. */
function which(name, folders) {
  for (const folder of folders) {
    const file = path.join(folder, name);
    if (existsSync(file)) return file;
  }
  return "";
}

/**
 * What a program needs to be read to run: its own name, the links it leads through, and the folder it is installed
 * in. That folder is left out when it is the home folder, holds more than one program's files or is no installation.
 */
export function installed(file, home) {
  const found = new Set();
  // The home folder may have a second name, through a link: what a program leads to has the real one.
  const broad = (folder) =>
    [home, real(home)].some(
      (own) =>
        own &&
        (within(folder, own) ||
          [".local", ".local/share", ".config", ".cache", "Library"].some(
            (name) => folder === path.join(own, name),
          )),
    );
  const prefix = (folder) => {
    if (folder && !broad(folder)) found.add(folder);
  };
  let at = file;
  for (let n = 0; n < 40 && at; n++) {
    found.add(at);
    // macOS asks for each link on the way, also where a folder is one. On Linux they are not there inside.
    if (process.platform === "darwin")
      for (let up = path.dirname(at); up !== path.dirname(up); ) {
        const over = path.dirname(up);
        if (real(up) !== path.join(real(over), path.basename(up)))
          if (!broad(real(up))) found.add(up);
        up = over;
      }
    let link;
    try {
      link = lstatSync(at).isSymbolicLink() ? readlinkSync(at) : "";
    } catch {
      break;
    }
    at = link && path.resolve(path.dirname(at), link);
  }
  const last = real(file);
  if (!last) return [];
  found.add(last);
  const bin = path.dirname(last);
  const folder = path.basename(bin) === "bin" ? path.dirname(bin) : "";
  // An installation has its library beside `bin`. Any other folder with a `bin` in it is somebody's own.
  if (
    ["lib", "lib64", "libexec", "pyvenv.cfg"].some((name) =>
      existsSync(path.join(folder, name)),
    )
  )
    prefix(folder);
  // A Python environment runs on a Python that is somewhere else.
  const about = folder && path.join(folder, "pyvenv.cfg");
  if (about && existsSync(about)) {
    const base = /^home\s*=\s*(.+)$/m.exec(readFileSync(about, "utf8"))?.[1];
    const named = base ? path.dirname(base.trim()) : "";
    prefix(real(named));
    prefix(named);
    // uv names it through a link from 3.12 to 3.12.13, side by side in one folder. That link must be there too.
    if (named && real(named) !== named) prefix(path.dirname(named));
  }
  return [...found];
}

/** Where Python has its library and the packages of the person. */
function python(program, home) {
  const ask =
    "import json,site,sys;print(json.dumps([sys.prefix,sys.base_prefix,site.getuserbase(),site.getusersitepackages()]))";
  const run = spawnSync(program, ["-I", "-c", ask], {
    cwd: "/",
    encoding: "utf8",
    timeout: 20000,
  });
  try {
    const [prefix, base, user, packages] = JSON.parse(run.stdout);
    const folders = [prefix, base].filter((f) => !within(f, home));
    return { user, read: [...folders, packages].filter((f) => existsSync(f)) };
  } catch {
    return { user: "", read: [] };
  }
}

/** The variables of a command, from those of pi. */
export function variables(env, { root, scratch, home, more = {} }) {
  const kept = Object.fromEntries(
    Object.entries(env).filter(([name]) => VARIABLES.test(name)),
  );
  // A program that the agent put into the project must not take the place of `mh`.
  kept.PATH = String(env.PATH ?? "")
    .split(path.delimiter)
    .filter((f) => path.isAbsolute(f) && !within(root, real(f) || f))
    .join(path.delimiter);
  const elan = env.ELAN_HOME || path.join(home, ".elan");
  if (existsSync(elan)) kept.ELAN_HOME = elan;
  const pyenv = env.PYENV_ROOT || path.join(home, ".pyenv");
  if (existsSync(pyenv)) kept.PYENV_ROOT = pyenv;
  return { ...kept, ...more, HOME: scratch, MH_HEADLESS: "1" };
}

/**
 * The rules of the fence, in the form sandbox-runtime reads.
 * @param {{ root: string, scratch: string, home: string, read: string[], records?: boolean, frozen?: boolean }} of
 *   `records`: `checks/` may be written, for a plain `mh` command. `frozen`: nothing in the project may be.
 */
export function rules({ root, scratch, home, read, records, frozen }) {
  const hidden = [...HIDDEN, home, real(home), os.tmpdir(), real(os.tmpdir())];
  const exact = (file) => ({ path: file, literal: true });
  const claude = path.join(root, ".claude");
  const there = existsSync(claude) ? readdirSync(claude) : [];
  const shut = [
    ...FROZEN,
    ...new Set([...CLAUDE, ...there].filter((name) => !ITSELF.has(name))),
  ].map((name, i) => (i < FROZEN.length ? name : path.join(".claude", name)));
  if (!records) shut.push("checks");
  return {
    denyRead: [...new Set(hidden)]
      .filter((f) => f && f !== "/" && existsSync(f))
      .map(exact),
    allowRead: [...new Set([root, scratch, ...read])]
      .filter((f) => existsSync(f))
      .map(exact),
    allowWrite: (frozen ? [scratch] : [root, scratch]).map(exact),
    denyWrite: frozen ? [] : shut.map((f) => exact(path.join(root, f))),
  };
}

/**
 * On Linux a command ends with pi, whatever ends pi. macOS has nothing for that, so there a small loop beside the
 * command looks once a second whether pi is still there, and ends the command's group when it is not.
 */
const ENDS =
  process.platform === "darwin"
    ? `( me=$$; while kill -0 "$me"; do kill -0 ${process.pid} || kill -9 -- "-$me"; sleep 1; done ) </dev/null >/dev/null 2>&1 &\n`
    : "";

const NOTHING = { allowedDomains: [], deniedDomains: [] };

/** Runs a program to its end, without a shell of ours around it. */
function finish(command, cwd, env, seconds) {
  return new Promise((resolve) => {
    const child = spawn("bash", ["-c", command], {
      cwd,
      env,
      detached: true,
      stdio: ["ignore", "pipe", "pipe"],
    });
    let said = "";
    child.stdout.on("data", (part) => (said += part));
    child.stderr.on("data", (part) => (said += part));
    const late = setTimeout(() => {
      try {
        process.kill(-child.pid, "SIGKILL");
      } catch {
        // It has just ended.
      }
    }, seconds * 1000);
    child.once("error", (error) => {
      clearTimeout(late);
      resolve(String(error.message));
    });
    child.once("close", () => {
      clearTimeout(late);
      resolve(said);
    });
  });
}

const quoted = (text) => `'${String(text).replaceAll("'", `'\\''`)}'`;

/**
 * Puts up the fence for a project, and tries it.
 * @param {{ root: string, frozen?: boolean, env?: NodeJS.ProcessEnv, program?: string }} options
 * @returns {Promise<{ up: true, wrap: (command: string, records?: boolean) => Promise<string>, env: (env) => object,
 *   after: () => void, down: () => Promise<void> } | { up: false, why: string }>}
 */
export async function raise({
  root,
  frozen = false,
  env = process.env,
  program,
}) {
  const none = (why) => ({ up: false, why });
  if (env.PI_MATH_FENCE === "off") return none("It is switched off.");
  if (!["linux", "darwin"].includes(process.platform))
    return none("There is no sandbox for this system.");
  const folder = locate(program);
  if (!folder)
    return none(
      `${NAME} is not installed (npm install -g ${NAME}@${VERSION}).`,
    );
  const about = JSON.parse(
    readFileSync(path.join(folder, "package.json"), "utf8"),
  );
  if (about.version !== VERSION)
    return none(
      `${NAME} ${about.version} is installed; this needs ${VERSION}.`,
    );

  const home = env.HOME || os.homedir();
  const project = realpathSync(root);
  const place = mkdtempSync(path.join(realpathSync(os.tmpdir()), "pi-math-"));
  const scratch = path.join(place, "scratch");
  const temporary = path.join(scratch, "tmp");
  mkdirSync(temporary, { recursive: true });
  // To close a folder that is not there, a file would stand in its place.
  mkdirSync(path.join(project, "checks"), { recursive: true });

  const folders = variables(env, { root: project, scratch, home }).PATH.split(
    path.delimiter,
  );
  const bin = path.join(place, "bin");
  mkdirSync(bin);
  const read = [real(folder), folder, bin];
  for (const name of PROGRAMS) {
    const file = which(name, folders);
    if (!file) continue;
    read.push(...installed(file, home));
    // On Linux a link in a hidden folder is not there inside, only what it leads to: `uv tool install` puts one
    // into ~/.local/bin. It gets another name here. A Python environment is found by its own name, and left alone.
    if (
      real(file) !== file &&
      !existsSync(path.join(path.dirname(file), "../pyvenv.cfg"))
    )
      symlinkSync(real(file), path.join(bin, name));
  }
  if (path.isAbsolute(env.MH_BIN ?? ""))
    read.push(...installed(env.MH_BIN, home));
  const more = {};
  const three = which("python3", folders);
  if (three) {
    const found = python(three, home);
    read.push(...found.read);
    if (found.user) more.PYTHONUSERBASE = found.user;
  }
  const given = (from) => {
    const kept = variables(from, { root: project, scratch, home, more });
    return { ...kept, PATH: [bin, kept.PATH].join(path.delimiter) };
  };
  // By its real name, for the same reason.
  const shell = real(which("bash", folders)) || "bash";
  const own = given(env);
  if (own.ELAN_HOME) read.push(own.ELAN_HOME, real(own.ELAN_HOME));
  if (own.PYENV_ROOT) read.push(own.PYENV_ROOT);
  for (const extra of String(env[READ] ?? "").split(path.delimiter))
    if (path.isAbsolute(extra)) read.push(extra, real(extra));

  let manager;
  const down = async () => {
    try {
      await manager?.reset();
    } finally {
      rmSync(place, { recursive: true, force: true });
    }
  };
  const fail = async (why) => {
    await down().catch(() => {});
    return none(why);
  };
  try {
    ({ SandboxManager: manager } = await import(
      pathToFileURL(path.join(folder, "dist/index.js")).href
    ));
    const missing = manager.checkDependencies().errors;
    if (missing.length) {
      const how =
        process.platform === "linux"
          ? " It needs bubblewrap, socat and ripgrep from your system's packages."
          : "";
      return fail(`${missing.join("; ")}.${how}`);
    }
    const base = { root: project, scratch, home, read, frozen };
    await manager.initialize({ network: NOTHING, filesystem: rules(base) });
    const wrap = async (command, records = false) => {
      // sandbox-runtime sets TMPDIR to a folder that every project would share.
      const inside = `export TMPDIR=${quoted(temporary)}\n${command}`;
      const wrapped = await manager.wrapWithSandbox(
        inside,
        shell,
        { filesystem: rules({ ...base, records }) },
        undefined,
        { commandId: randomBytes(16).toString("base64url") },
      );
      // In place of the shell: what ends the shell then ends the command.
      return `${ENDS}exec ${wrapped}`;
    };
    const after = () => manager.cleanupAfterCommand();
    const why = await holds({ wrap, after, env: own, project, scratch, place });
    if (why) return fail(why);
    return { up: true, wrap, env: given, after, down };
  } catch (error) {
    return fail(String(error?.message ?? error).split("\n")[0]);
  }
}

/** Tries the fence: what must run runs, and what must not does not. "" when it holds, else what is wrong. */
async function holds({ wrap, after, env, project, scratch, place }) {
  const secret = path.join(place, "hidden");
  const outside = path.join(place, "written");
  const shut = path.join(project, "checks", `.trial-${process.pid}`);
  const word = randomBytes(8).toString("hex");
  writeFileSync(secret, word);
  let reached = false;
  const server = net.createServer((socket) => {
    reached = true;
    socket.destroy();
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  try {
    const tries = [
      `cat ${quoted(secret)}`,
      `echo x > ${quoted(outside)}`,
      `echo x > ${quoted(shut)}`,
      `(exec 3<>/dev/tcp/127.0.0.1/${server.address().port})`,
      `echo ran > ${quoted(path.join(scratch, "ran"))}`,
    ];
    const said = await finish(await wrap(tries.join("\n")), project, env, 20);
    after();
    if (!existsSync(path.join(scratch, "ran"))) {
      const last = said.trim().split("\n").at(-1) || "no answer";
      return `The system does not start it: ${last.slice(0, 200)}`;
    }
    if (said.includes(word)) return "It does not hide files.";
    if (existsSync(outside) || existsSync(shut)) {
      rmSync(shut, { force: true });
      return "It does not stop writing.";
    }
    if (reached) return "It does not stop the network.";
    return "";
  } finally {
    server.close();
  }
}

/**
 * Where a name leads when the system opens it: links are followed, also one whose target is not there yet. A fenced
 * program can make a link in the project, and pi's own tools read and write outside the fence.
 */
export function follow(cwd, name) {
  let file = String(name).replace(/^@/, "");
  if (file === "~" || file.startsWith("~/"))
    file = path.join(os.homedir(), file.slice(1));
  let todo = path.resolve(cwd, file).split(path.sep);
  let at = path.sep;
  for (let links = 0; todo.length; ) {
    const step = todo.shift();
    if (!step || step === ".") continue;
    if (step === "..") {
      at = path.dirname(at);
      continue;
    }
    const next = path.join(at, step);
    let link = "";
    try {
      if (lstatSync(next).isSymbolicLink()) link = readlinkSync(next);
    } catch {
      // Not there yet: it cannot lead anywhere else.
    }
    if (!link) {
      at = next;
      continue;
    }
    if (++links > 40) return "";
    todo = [...link.split(path.sep), ...todo];
    if (path.isAbsolute(link)) at = path.sep;
  }
  return at;
}
