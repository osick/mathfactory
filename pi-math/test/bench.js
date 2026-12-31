// What the tests with a real pi need: a practice project made by `mh init`, pi started the way a window would
// start it (RPC mode), and a home folder of its own, so that nothing of the person's is read or written.

import { spawn, spawnSync } from "node:child_process";
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import os from "node:os";
import path from "node:path";
import readline from "node:readline";
import { fileURLToPath } from "node:url";

export const PACKAGE = path.dirname(
  path.dirname(fileURLToPath(import.meta.url)),
);
const find = (name) =>
  spawnSync("sh", ["-c", `command -v ${name}`], {
    encoding: "utf8",
  }).stdout.trim();
const local = path.join(PACKAGE, "node_modules", ".bin", "pi");
export const PI = process.env.MF_PI || (existsSync(local) ? local : find("pi"));
export const MH = process.env.MF_MH || find("mh");
/** Why the tests with a real pi cannot run here, or "" when they can. */
export const MISSING = !PI
  ? "pi is not installed (npm install in pi-math/)"
  : !MH
    ? "mh is not installed (set MF_MH)"
    : "";

const PROBLEM = `# Sums of odd numbers

## The question

What is $1 + 3 + 5 + \\dots + (2n-1)$ for a positive integer $n$?

## What would count as an answer

A closed formula in $n$ with a proof for every $n$, written so that a second-year student can follow each step
without having to fill in an argument of their own.
`;

/**
 * A scratch folder with a home, pi's settings for the scripted model, and a project `odd`.
 * @param {{ port: number, accepted?: boolean, online?: boolean, settings?: object }} options the scripted model's
 *   port; whether the question is accepted; whether pi may use the network, without which it fetches no list of
 *   models (it then also makes its own requests at a start); what pi's settings file holds
 */
export function bench({ port, accepted = true, online = false, settings }) {
  const dir = mkdtempSync(path.join(os.tmpdir(), "pi-math-"));
  const home = path.join(dir, "home");
  const agent = path.join(dir, "agent");
  const bin = path.join(dir, "bin");
  for (const folder of [home, agent, bin]) mkdirSync(folder);
  writeFileSync(
    path.join(home, ".gitconfig"),
    "[user]\n\tname = Test\n\temail = test@example.invalid\n",
  );
  writeFileSync(path.join(bin, "mh"), `#!/bin/sh\nexec "${MH}" "$@"\n`, {
    mode: 0o755,
  });
  writeFileSync(
    path.join(agent, "models.json"),
    JSON.stringify({
      providers: {
        scripted: {
          name: "Scripted (no model)",
          baseUrl: `http://127.0.0.1:${port}/v1`,
          api: "openai-completions",
          apiKey: "none",
          models: [
            {
              id: "scripted-1",
              name: "Scripted",
              cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
            },
          ],
        },
      },
    }),
  );
  if (settings)
    writeFileSync(path.join(agent, "settings.json"), JSON.stringify(settings));
  const env = {
    HOME: home,
    PATH: `${bin}:${path.dirname(PI)}:${path.dirname(process.execPath)}:/usr/bin:/bin`,
    PI_CODING_AGENT_DIR: agent,
    ...(online ? { PI_SKIP_VERSION_CHECK: "1" } : { PI_OFFLINE: "1" }),
    GIT_CONFIG_GLOBAL: path.join(home, ".gitconfig"),
    GIT_CONFIG_NOSYSTEM: "1",
    LANG: "C.UTF-8",
    // The questions of a session without a sandbox; fence.test.js puts it up.
    PI_MATH_FENCE: "off",
  };
  const project = path.join(dir, "odd");
  const sh = (command, cwd = project, more = {}) =>
    spawnSync("sh", ["-c", command], {
      cwd,
      env: { ...env, ...more },
      encoding: "utf8",
    });
  const made = sh('mh init odd --title "Sums of odd numbers"', dir);
  if (made.status !== 0) throw new Error(`mh init: ${made.stderr}`);
  writeFileSync(path.join(project, "PROBLEM.md"), PROBLEM);
  if (accepted) {
    const said = sh("mh problem accept");
    if (said.status !== 0)
      throw new Error(`mh problem accept: ${said.stderr}${said.stdout}`);
  }
  sh("git add -A && git commit -qm Start");
  return {
    dir,
    project,
    agent,
    env,
    sh,
    /** Every file under checks/, the folder only `mh` writes. */
    checks: () =>
      existsSync(path.join(project, "checks"))
        ? readdirSync(path.join(project, "checks"), { recursive: true })
            .map(String)
            .sort()
        : [],
    remove: () => rmSync(dir, { recursive: true, force: true }),
  };
}

const SCRIPTED = ["--provider", "scripted", "--model", "scripted-1"];
const PLAIN = ["--no-mcp", "-e", PACKAGE];
const OPTIONS = [...SCRIPTED, ...PLAIN];

/** pi as a window would run it: one process, orders and answers as lines of JSON. */
export class Pi {
  /**
   * @param {ReturnType<typeof bench>} at @param {string[]} more options @param {Record<string, string>} env
   * @param {{ model?: boolean }} [options] `model: false` starts pi without naming the scripted model
   */
  constructor(at, more = [], env = {}, { model = true } = {}) {
    this.at = at;
    this.child = spawn(
      PI,
      [
        "--mode",
        "rpc",
        ...(model ? OPTIONS : PLAIN),
        "--session-dir",
        path.join(at.dir, "sessions"),
        ...more,
      ],
      {
        cwd: at.project,
        env: { ...at.env, ...env },
        stdio: ["pipe", "pipe", "pipe"],
      },
    );
    // Kept from the start: pi may end by itself, before anybody waits for it.
    this.closed = new Promise((resolve) => this.child.once("close", resolve));
    this.errors = "";
    /** What pi was asked to show without a question: `{ message, notifyType }`. */
    this.notices = [];
    this.child.stderr.on("data", (chunk) => (this.errors += chunk));
    this.lines = readline
      .createInterface({ input: this.child.stdout })
      [Symbol.asyncIterator]();
    this.count = 0;
  }

  send(record) {
    this.child.stdin.write(`${JSON.stringify(record)}\n`);
  }

  async read() {
    const { value, done } = await this.lines.next();
    if (done) throw new Error(`pi ended. ${this.errors.slice(-600)}`);
    const record = JSON.parse(value);
    if (record.type === "extension_ui_request" && record.method === "notify")
      this.notices.push({
        message: record.message,
        notifyType: record.notifyType,
      });
    return record;
  }

  /** The models pi offers at this moment. */
  async models() {
    return (await this.call({ type: "get_available_models" })).data.models;
  }

  /** What pi says about the session: its model, its file, ... */
  async state() {
    return (await this.call({ type: "get_state" })).data;
  }

  /** A command that is answered at once (`get_state`, `bash`, ...). */
  async call(command) {
    const id = `call-${++this.count}`;
    this.send({ id, ...command });
    for (;;) {
      const record = await this.read();
      if (record.type === "response" && record.id === id) return record;
    }
  }

  /**
   * One order, to its end.
   * @param {string} message @param {(question: { title: string, options: string[] }) => string | undefined} answer
   *   what the person answers when asked; by default they say no
   * @returns {Promise<{ text: string, tools: { name: string, refused: boolean, said: string }[], asked: { title: string, options: string[] }[] }>}
   */
  async order(message, answer = (question) => question.options.at(-1)) {
    const seen = { text: "", tools: [], asked: [] };
    this.send({ id: `order-${++this.count}`, type: "prompt", message });
    for (;;) {
      const record = await this.read();
      if (
        record.type === "extension_ui_request" &&
        record.method === "select"
      ) {
        const question = { title: record.title, options: record.options };
        seen.asked.push(question);
        const value = answer(question);
        this.send({
          type: "extension_ui_response",
          id: record.id,
          ...(value === undefined ? { cancelled: true } : { value }),
        });
      } else if (
        record.type === "message_update" &&
        record.assistantMessageEvent?.type === "text_delta"
      ) {
        seen.text += record.assistantMessageEvent.delta;
      } else if (record.type === "tool_execution_end") {
        const said = (record.result?.content ?? [])
          .map((part) => part.text ?? "")
          .join(" ");
        seen.tools.push({
          name: record.toolName,
          refused: Boolean(record.isError),
          said,
        });
      } else if (record.type === "agent_settled") {
        return seen;
      }
    }
  }

  async close() {
    this.child.stdin.end();
    await this.closed;
  }
}

/** A program run to its end without holding up this process, which also plays the model. */
export function run(program, args, { cwd, env, input = "" }) {
  return new Promise((resolve) => {
    const child = spawn(program, args, {
      cwd,
      env,
      stdio: ["pipe", "pipe", "pipe"],
    });
    const got = { status: null, stdout: "", stderr: "" };
    child.stdout.on("data", (chunk) => (got.stdout += chunk));
    child.stderr.on("data", (chunk) => (got.stderr += chunk));
    const late = setTimeout(() => child.kill("SIGKILL"), 60000);
    child.once("close", (status) => {
      clearTimeout(late);
      resolve({ ...got, status });
    });
    child.stdin.end(input);
  });
}

/** pi for one order with nobody there (`pi --print`), as `mh run` starts a program. */
export function unattended(at, order, more = [], env = {}) {
  return run(PI, ["--print", ...OPTIONS, "--no-session", ...more], {
    cwd: at.project,
    env: { ...at.env, ...env },
    input: order,
  });
}
