// Which shell commands and file paths run without a question, which are put to the mathematician, and which
// are refused. Pure functions: no pi, no MathHarness, no file is read. MathHarness's own rules (the signature,
// checks/, the frozen question) are asked from `mh hook` in harness.js, not repeated here.
//
// `command` is for a session without a sandbox: a program that is allowed to run, such as python3, can then do
// whatever the account can. `fenced` is for one with it (fence.js).

import path from "node:path";

/** Runs without a question. `mh` is listed by subcommand below. */
export const BASE = [
  "cd",
  "pwd",
  "ls",
  "cat",
  "head",
  "tail",
  "wc",
  "grep",
  "which",
  "echo",
  "true",
  "git status",
  "git diff",
  "git log",
];

/**
 * `mh` subcommands that are asked: they start other programs (`run`; `verify` runs the commands written in the
 * statements, and Lean), open the browser (`view`), or rewrite the project's own tools (`init`, `upgrade`).
 */
const MH_ASKED = new Set(["run", "init", "upgrade", "verify", "view"]);

/** Folders in a project that hold programs or settings a later session would run. Writing there is asked. */
const PROTECTED = new Set([".git", ".pi", ".claude", ".agents"]);

const DEVICES = new Set(["/dev/null", "/dev/stdout", "/dev/stderr"]);

/** Programs that write to the files they are given. Asked like any other; refused when aimed at checks/. */
const WRITERS = new Set(
  "cp mv rm tee touch ln install sed truncate dd rsync mkdir rmdir chmod".split(
    " ",
  ),
);

const ONLY_MH = "checks/ is written by mh only.";
const SETTINGS =
  "mh.toml is changed with the edit tool only, where it is checked that the question stays as it was accepted.";

/**
 * Splits a command line into simple commands.
 * @returns {{ segments: { words: string[], redirects: string[] }[], unclear: string }}
 * `unclear` names the first construct this reader does not follow (a substitution, a group, a here-document);
 * such a command is always asked.
 */
export function split(command) {
  const segments = [];
  let words = [];
  let redirects = [];
  let word = null;
  let unclear = "";
  let target = false; // the next word is where a redirection goes
  const close = () => {
    if (word === null) return;
    if (target) redirects.push(word);
    else words.push(word);
    word = null;
    target = false;
  };
  const end = () => {
    close();
    if (words.length || redirects.length) segments.push({ words, redirects });
    words = [];
    redirects = [];
  };
  const flag = (what) => {
    unclear ||= what;
  };
  const text = String(command);
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const two = text.slice(i, i + 2);
    if (c === "'") {
      const stop = text.indexOf("'", i + 1);
      if (stop < 0) flag("an open quote");
      word = (word ?? "") + text.slice(i + 1, stop < 0 ? text.length : stop);
      i = stop < 0 ? text.length : stop;
    } else if (c === '"') {
      word ??= "";
      for (i++; i < text.length && text[i] !== '"'; i++) {
        if (text[i] === "\\" && i + 1 < text.length) word += text[++i];
        else {
          if (text[i] === "`" || text.slice(i, i + 2) === "$(")
            flag("a command inside a command");
          else if (text[i] === "$") flag("a variable");
          word += text[i];
        }
      }
      if (i >= text.length) flag("an open quote");
    } else if (c === "\\" && i + 1 < text.length) {
      word = (word ?? "") + text[++i];
    } else if (c === " " || c === "\t") {
      close();
    } else if (c === "\n" || c === ";") {
      end();
    } else if (two === "&&" || two === "||") {
      end();
      i++;
    } else if (c === "|") {
      end();
    } else if (c === "`" || two === "$(" || two === "<(" || two === ">(") {
      flag("a command inside a command");
      word = (word ?? "") + c;
    } else if (c === "$") {
      flag("a variable");
      word = (word ?? "") + c;
    } else if (c === "(" || c === ")" || c === "{" || c === "}") {
      flag("a group of commands");
      close();
    } else if (c === "#" && word === null) {
      const stop = text.indexOf("\n", i);
      i = stop < 0 ? text.length : stop - 1;
    } else if (c === ">" || c === "<") {
      if (two === "<<") flag("a here-document");
      // `2>` and `&>`: the digit or the ampersand belongs to the redirection, not to a word.
      if (word !== null && /^(?:\d|&)$/.test(word)) word = null;
      close();
      while (text[i + 1] === ">" || text[i + 1] === "<") i++;
      const stream = /^&(?:\d+|-)(?=[\s;|&)]|$)/.exec(text.slice(i + 1));
      if (stream) {
        // `2>&1`: to another stream of the same program, no file.
        i += stream[0].length;
      } else {
        if (text[i + 1] === "&") i++; // `>&file`: both streams into a file
        target = true;
      }
    } else if (c === "&") {
      if (text[i + 1] === ">") continue; // `&>file`, handled with the `>`
      end(); // in the background
    } else {
      word = (word ?? "") + c;
    }
  }
  end();
  if (target) flag("a redirection without a file");
  return { segments, unclear };
}

/** What a command is called when it is allowed: `python3`, `git commit`, `mh run`, `mh review --via`. */
export function key(words) {
  const [program, ...rest] = words;
  if (
    !program ||
    /^[A-Za-z_][A-Za-z0-9_]*=/.test(program) ||
    program.includes("/")
  )
    return "";
  if (program === "mh" || program === "mathharness") {
    const args = rest[0] === "-C" ? rest.slice(2) : rest;
    const sub = args.find((a) => !a.startsWith("-")) ?? "";
    if (args.some((a) => a === "--via" || a.startsWith("--via=")))
      return `mh ${sub} --via`;
    return sub ? `mh ${sub}` : "mh";
  }
  if (program === "git") {
    const sub = rest[0] ?? "";
    return sub && !sub.startsWith("-") ? `git ${sub}` : "";
  }
  return program;
}

/**
 * Where a path lies: "inside" the project, in a "protected" folder of it, in "checks", its "settings" (mh.toml),
 * or "outside".
 * Names are compared, links are not followed.
 */
export function place(root, cwd, name) {
  let file = String(name);
  if (file.startsWith("@")) file = file.slice(1); // pi accepts @path
  if (file === "~" || file.startsWith("~/") || file.includes("$"))
    return "outside";
  const rel = path.relative(root, path.resolve(cwd, file));
  if (rel === "..") return "outside";
  if (rel.startsWith(`..${path.sep}`) || path.isAbsolute(rel)) return "outside";
  const first = rel.split(path.sep)[0];
  if (first === "checks") return "checks";
  if (rel === "mh.toml") return "settings";
  if (PROTECTED.has(first)) return "protected";
  return "inside";
}

const leaves = (word) =>
  word.startsWith("/") ||
  word.startsWith("~") ||
  /(?:^|\/)\.\.(?:\/|$)/.test(word);

/**
 * @param {string} command the shell command an agent wants to run
 * @param {{ root: string, cwd: string, allowed?: Iterable<string> }} where the project, the folder the command
 *   starts in, and what the mathematician or the start options allowed beyond BASE
 * @returns {{ action: "allow" } | { action: "ask", why: string, keys: string[] } | { action: "block", reason: string }}
 * `keys` is what "do not ask again" would allow; it is empty when the question is about more than the programs.
 */
export function command(command, { root, cwd, allowed = [] }) {
  const { segments, unclear } = split(command);
  const free = new Set([...BASE, ...allowed]);
  const keys = [];
  let why = unclear ? `it uses ${unclear}, which is not checked` : "";
  let here = cwd;
  for (const { words, redirects } of segments) {
    const name = key(words);
    for (const file of redirects) {
      if (DEVICES.has(file)) continue;
      const at = place(root, here, file);
      if (at === "checks") return { action: "block", reason: ONLY_MH };
      if (at === "settings") return { action: "block", reason: SETTINGS };
      if (at !== "inside")
        why ||= `it writes to ${file}, ${at === "outside" ? "outside the project" : "a folder of settings and programs"}`;
    }
    const git = name.startsWith("git ") && free.has(name);
    for (const [n, word] of words.slice(1).entries()) {
      const option = word.startsWith("-");
      const value =
        option && word.includes("=") ? word.slice(word.indexOf("=") + 1) : word;
      const at = place(root, here, value);
      if (leaves(value) && !DEVICES.has(value) && at === "outside")
        why ||= `it reaches outside the project (${value})`;
      if (WRITERS.has(words[0]) && !option && at === "checks")
        return { action: "block", reason: ONLY_MH };
      // git's reading commands can write a file or start a program of the project's choosing.
      if (git && /^--output(?:=|$)/.test(word)) {
        const to = place(
          root,
          here,
          word.includes("=") ? value : (words[n + 2] ?? ""),
        );
        if (to === "checks") return { action: "block", reason: ONLY_MH };
        if (to === "settings") return { action: "block", reason: SETTINGS };
        why ||= "it writes a file (--output)";
      }
      if (git && (word === "--ext-diff" || word === "--textconv"))
        why ||= `it may start a program (${word})`;
    }
    if (name === "cd") {
      const to = words[1] ?? "~";
      const at = place(root, here, to);
      if (at === "checks")
        return { action: "block", reason: `${ONLY_MH} Do not work in it.` };
      if (at === "outside") why ||= `it leaves the project (${to})`;
      here = path.resolve(here, to);
      continue;
    }
    if (!name) {
      why ||= `\`${words[0] ?? ""}\` is not a plain program name`;
      continue;
    }
    if (free.has(name)) continue;
    if (
      (name === "mh" || name.startsWith("mh ")) &&
      !name.endsWith("--via") &&
      !MH_ASKED.has(name.slice(3))
    )
      continue;
    if (!keys.includes(name)) keys.push(name);
  }
  if (why) return { action: "ask", why, keys: [] };
  if (keys.length)
    return {
      action: "ask",
      why: `${keys.map((k) => `\`${k}\``).join(" and ")} ${keys.length > 1 ? "are" : "is"} not on the list`,
      keys,
    };
  return { action: "allow" };
}

/**
 * What needs more than the fence gives: the network, the person's Git name and keys, another agent, the browser, or
 * the project's own tools. It runs outside, after the same question as without a fence.
 */
const OUTSIDE = new Set([
  "git commit",
  "git push",
  "git pull",
  "git fetch",
  "git clone",
  "mh run",
  "mh view",
  "mh init",
  "mh upgrade",
]);
const outside = (name) => OUTSIDE.has(name) || name.endsWith(" --via");

/**
 * The same for a session in which the fence is up: what runs inside needs no question.
 * @returns {{ action: "allow", place: "inside" | "outside", records?: boolean } | { action: "ask", why: string,
 *   keys: string[], place: "outside" } | { action: "block", reason: string }}
 * `records`: MathHarness alone runs, and may write its records under checks/.
 */
export function fenced(text, where) {
  const plain = command(text, where);
  if (plain.action === "block") return plain;
  const { segments, unclear } = split(text);
  const names = segments.map(({ words }) => key(words));
  if (names.some(outside)) {
    const other = names.find(
      (name) =>
        !outside(name) && !name.startsWith("git ") && !BASE.includes(name),
    );
    if (other !== undefined)
      return {
        action: "block",
        reason:
          `\`${names.find(outside)}\` runs outside the sandbox and the rest inside it. ` +
          "Give it in a command of its own.",
      };
    return { ...plain, place: "outside" };
  }
  const records =
    !unclear &&
    segments.length === 1 &&
    /^mh(?: |$)/.test(names[0]) &&
    /^mh(?:athharness)?$/.test(segments[0].words[0]);
  return { action: "allow", place: "inside", records };
}

/**
 * A file tool. Reading is free inside the project. Writing is free there too, outside the protected folders;
 * what MathHarness forbids (checks/, the frozen question) is asked from `mh hook` by the caller.
 * mh.toml is asked, and the caller then checks that the question stays as it was accepted ("settings").
 * @returns {{ action: "allow" | "harness" } | { action: "ask", why: string, then?: "settings" } | { action: "block", reason: string }}
 */
export function file(writes, name, { root, cwd }) {
  const at = place(root, cwd, name);
  if (at === "outside")
    return {
      action: "ask",
      why: `it ${writes ? "writes" : "reads"} outside the project (${name})`,
    };
  if (!writes) return { action: "allow" };
  if (at === "checks")
    return {
      action: "block",
      reason: `${ONLY_MH} Record a review with \`mh review\`.`,
    };
  if (at === "settings")
    return {
      action: "ask",
      why: "it changes mh.toml, the project's settings",
      then: "settings",
    };
  if (at === "protected")
    return {
      action: "ask",
      why: `it writes to ${name}, a folder of settings and programs`,
    };
  return { action: "harness" };
}
