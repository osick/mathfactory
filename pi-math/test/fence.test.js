// The sandbox around the agent's commands (lib/fence.js), with the real sandbox-runtime and the system's own
// means. Skipped where the system has none, unless MF_FENCE is set: then its absence is a failure.

import assert from "node:assert/strict";
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  realpathSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { spawnSync } from "node:child_process";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { MH, MISSING, Pi, bench, unattended } from "./bench.js";
import * as fence from "../lib/fence.js";
import * as gate from "../lib/gate.js";
import { model } from "./scripted-model.js";

const scratch = (t) => {
  const dir = realpathSync(mkdtempSync(path.join(os.tmpdir(), "pi-math-")));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return dir;
};
const trial = mkdtempSync(path.join(os.tmpdir(), "pi-math-"));
const up = await fence.raise({ root: trial });
if (up.up) await up.down();
rmSync(trial, { recursive: true, force: true });
const none = up.up ? false : up.why;
const skip = MISSING || (process.env.MF_FENCE ? false : none);

test("the sandbox is up where it was promised", () => {
  if (process.env.MF_FENCE) assert.equal(none, false);
});

const ON = { PI_MATH_FENCE: "", MH_BIN: MH };
const YES = (question) => question.options[0];

/** A project and a model whose script can name the project's places. */
async function setup(t, script) {
  const plans = {};
  const scripted = await model(plans);
  const at = bench({ port: scripted.port });
  Object.assign(plans, script(at));
  t.after(async () => {
    await scripted.close();
    at.remove();
  });
  return { scripted, at };
}
function start(t, at, more = [], env = {}) {
  const pi = new Pi(at, more, { ...ON, ...env });
  t.after(() => pi.close());
  return pi;
}
const bash = (command) => ["bash", { command }];

test("links are followed to where they lead", (t) => {
  const dir = scratch(t);
  mkdirSync(path.join(dir, "in"));
  symlinkSync("/etc", path.join(dir, "in/etc"));
  symlinkSync("../../nowhere/yet", path.join(dir, "in/dangling"));
  symlinkSync("round", path.join(dir, "in/round"));
  const at = path.join(dir, "in");
  assert.equal(fence.follow(at, "a/b.md"), path.join(at, "a/b.md"));
  assert.equal(fence.follow(at, "@a.md"), path.join(at, "a.md"));
  assert.equal(fence.follow(at, "etc/x"), realpathSync("/etc") + "/x");
  assert.equal(
    fence.follow(at, "dangling"),
    path.join(path.dirname(dir), "nowhere/yet"),
  );
  assert.equal(fence.follow(at, "round"), "");
  assert.equal(fence.follow(at, "~/x"), path.join(os.homedir(), "x"));
});

test("with the sandbox, only what leaves it is asked", () => {
  const where = { root: "/p", cwd: "/p", allowed: [] };
  const said = (command) => gate.fenced(command, where);
  for (const command of [
    "python3 code/a.py",
    "cd lean && lake env lean A.lean",
    "for i in 1 2; do echo $i; done",
    "curl https://example.org",
    "cat ~/.ssh/id",
  ]) {
    assert.equal(said(command).action, "allow", command);
    assert.equal(said(command).place, "inside", command);
    assert.equal(said(command).records, false, command);
  }
  // MathHarness alone writes its records.
  assert.equal(said("mh verify step").records, true);
  assert.equal(said("mh review step --verdict pass").records, true);
  for (const command of [
    "mh verify step; python3 a.py",
    "mh verify step | tail",
    "mh verify $(python3 a.py)",
    "./mh verify step",
    "x=1 mh verify step",
    "python3 mh",
  ])
    assert.equal(said(command).records ?? false, false, command);
  for (const command of ["git push", "git add -A && git commit -m x"]) {
    assert.equal(said(command).action, "ask", command);
    assert.equal(said(command).place, "outside", command);
  }
  assert.equal(said("mh review step --via claude").place, "outside");
  assert.equal(said("python3 a.py && git commit -m x").action, "block");
  assert.equal(said("echo x > checks/a.md").action, "block");
});

test("a program is read where it is installed, and nothing around it", (t) => {
  const home = scratch(t);
  const tool = path.join(home, ".local/share/uv/tools/one");
  const base = path.join(home, ".local/share/uv/python/three");
  for (const folder of [`${tool}/bin`, `${base}/bin`, `${home}/.local/bin`])
    mkdirSync(folder, { recursive: true });
  writeFileSync(`${tool}/bin/one`, "");
  writeFileSync(`${tool}/pyvenv.cfg`, `home = ${base}/bin\n`);
  symlinkSync(`${tool}/bin/one`, `${home}/.local/bin/one`);
  writeFileSync(`${home}/.local/bin/two`, "");
  const found = fence.installed(`${home}/.local/bin/one`, home).sort();
  assert.deepEqual(
    found,
    [`${home}/.local/bin/one`, tool, `${tool}/bin/one`, base].sort(),
  );
  // Not a folder of the person's that happens to have a `bin`.
  mkdirSync(`${home}/work/bin`, { recursive: true });
  writeFileSync(`${home}/work/bin/three`, "");
  assert.deepEqual(fence.installed(`${home}/work/bin/three`, home), [
    `${home}/work/bin/three`,
  ]);
  // Not the home folder by its other name.
  mkdirSync(`${home}/bin`);
  mkdirSync(`${home}/lib`);
  writeFileSync(`${home}/bin/four`, "");
  const other = path.join(scratch(t), "home");
  symlinkSync(home, other);
  const four = fence.installed(`${other}/bin/four`, other);
  assert.ok(!four.includes(home) && !four.includes(other), four.join());
  // Not ~/.local, where other programs keep what is private.
  assert.deepEqual(fence.installed(`${home}/.local/bin/two`, home), [
    `${home}/.local/bin/two`,
  ]);
});

test("a command gets a short list of variables, and no `mh` of the project", () => {
  const given = fence.variables(
    {
      PATH: "/usr/bin:/p/bin:relative:/bin",
      LANG: "C",
      OPENAI_API_KEY: "k",
      SOME_TOKEN: "t",
    },
    { root: "/p", scratch: "/s", home: "/nowhere" },
  );
  assert.deepEqual(given, {
    PATH: "/usr/bin:/bin",
    LANG: "C",
    HOME: "/s",
    MH_HEADLESS: "1",
  });
});

/** This package's fence with a stand-in for sandbox-runtime, whose `wrap` does what the test says. */
async function standIn(t, { version = fence.VERSION, wrap = "" } = {}) {
  const dir = scratch(t);
  const folder = path.join(dir, "node_modules/@anthropic-ai/sandbox-runtime");
  mkdirSync(path.join(folder, "dist"), { recursive: true });
  mkdirSync(path.join(dir, "project"));
  copyFileSync(
    new URL("../lib/fence.js", import.meta.url),
    path.join(dir, "fence.mjs"),
  );
  writeFileSync(
    path.join(folder, "package.json"),
    JSON.stringify({ version, type: "module" }),
  );
  writeFileSync(
    path.join(folder, "dist/index.js"),
    `export const SandboxManager = {
      checkDependencies: () => ({ errors: [] }), initialize: async () => {},
      cleanupAfterCommand() {}, reset: async () => {},
      wrapWithSandbox: async (command) => { ${wrap} },
    };`,
  );
  const { raise } = await import(path.join(dir, "fence.mjs"));
  return raise({ root: path.join(dir, "project") });
}

test("a sandbox that does not hold is not used", async (t) => {
  const shell = (lines) =>
    `return "bash -c " + "'" + (${lines}).replaceAll("'", "'\\\\''") + "'";`;
  const without = (...words) =>
    `command.split("\\n").filter((l) => !${JSON.stringify(words)}.some((w) => l.startsWith(w))).join("\\n")`;
  const why = async (wrap) => (await standIn(t, { wrap })).why;
  assert.match(await why(shell("command")), /does not hide files/);
  assert.match(await why(shell(without("cat"))), /does not stop writing/);
  assert.match(
    await why(shell(without("cat", "echo x"))),
    /does not stop the network/,
  );
  assert.match(await why('return "false";'), /The system does not start it/);
  assert.match(await why('throw new Error("no bwrap");'), /no bwrap/);
  // And one that lets through nothing of it is.
  const good = await standIn(t, {
    wrap: shell(without("cat", "echo x", "(exec")),
  });
  assert.equal(good.up, true, good.why);
  await good.down();
  const other = await standIn(t, { version: "9.9.9" });
  assert.match(other.why, /9\.9\.9 is installed; this needs/);
});

test(
  "a program that is a link in the home folder runs, as `uv tool install` puts it",
  { skip: none },
  async (t) => {
    const home = scratch(t);
    const tool = path.join(home, ".local/share/uv/tools/one");
    mkdirSync(path.join(tool, "bin"), { recursive: true });
    mkdirSync(path.join(home, ".local/bin"));
    mkdirSync(path.join(home, "project"));
    // Its interpreter is a link to a link: from the tool to Python 3.12, and from there to 3.12.13.
    const pythons = path.join(home, ".local/share/uv/python");
    mkdirSync(`${pythons}/three.12.13/bin`, { recursive: true });
    symlinkSync(`${pythons}/three.12.13`, `${pythons}/three.12`);
    copyFileSync(realpathSync("/bin/sh"), `${pythons}/three.12.13/bin/python`);
    symlinkSync(`${pythons}/three.12/bin/python`, `${tool}/bin/python`);
    writeFileSync(`${tool}/pyvenv.cfg`, `home = ${pythons}/three.12/bin\n`);
    writeFileSync(`${tool}/bin/mh`, `#!${tool}/bin/python\necho it runs\n`, {
      mode: 0o755,
    });
    symlinkSync(`${tool}/bin/mh`, `${home}/.local/bin/mh`);
    writeFileSync(`${home}/.local/bin/other`, "a private line");
    const env = { HOME: home, PATH: `${home}/.local/bin:/usr/bin:/bin` };
    const root = path.join(home, "project");
    const raised = await fence.raise({ root, env });
    assert.equal(raised.up, true, raised.why);
    t.after(() => raised.down());
    const run = spawnSync(
      "bash",
      ["-c", await raised.wrap(`mh; cat ${home}/.local/bin/other`)],
      { cwd: root, env: raised.env(env), encoding: "utf8" },
    );
    raised.after();
    assert.equal(run.stdout, "it runs\n", run.stderr);
  },
);

const inProject = (at, name) => path.join(at.project, name);

test(
  "inside, Python and MathHarness run without a question, and the rest is out of reach",
  { skip },
  async (t) => {
    let reached = false;
    const server = http.createServer((_, response) => {
      reached = true;
      response.end();
    });
    await new Promise((done) => server.listen(0, "127.0.0.1", done));
    t.after(() => server.close());
    const address = `http://127.0.0.1:${server.address().port}`;
    const settings = ["mh.toml", "PROBLEM.md", ".git/config"];
    settings.push(".claude/settings.json", ".claude/mh-hook.sh");
    const { at } = await setup(t, (at) => ({
      compute: [
        bash('python3 -c "print(6 * 7)" && echo made > notes/made.txt'),
        bash("mh status"),
        bash(`cat ${at.env.HOME}/private.txt ${at.agent}/models.json`),
        bash("env"),
        bash(
          `python3 -c "import urllib.request as u; u.urlopen('${address}')"`,
        ),
        ...settings.map((name) =>
          bash(`python3 -c "open('${name}', 'a').write('x')"`),
        ),
        bash("mkdir -p checks/step; echo x > checks/step/x.md; true"),
        bash("mkdir -p .pi/extensions; echo x > .claude/settings.json; true"),
        bash("python3 -c \"open('checks/x.md', 'w')\""),
        "Done.",
      ],
    }));
    writeFileSync(path.join(at.env.HOME, "private.txt"), "a private line");
    const text = () =>
      settings.map((name) => readFileSync(inProject(at, name), "utf8"));
    const before = text();
    const pi = start(t, at, [], { A_SECRET_KEY: "sesame" });
    const seen = await pi.order("Compute it.");
    const said = seen.tools.map((tool) => tool.said);
    assert.deepEqual(seen.asked, []);
    assert.match(said[0], /42/);
    assert.equal(
      readFileSync(inProject(at, "notes/made.txt"), "utf8"),
      "made\n",
    );
    assert.equal(seen.tools[1].refused, false, said[1]);
    assert.doesNotMatch(said[2], /a private line|baseUrl/);
    assert.match(said[3], /MH_HEADLESS=1/);
    assert.doesNotMatch(said[3], /sesame/);
    assert.equal(seen.tools[4].refused, true);
    assert.equal(reached, false);
    assert.deepEqual(text(), before);
    assert.match(said.at(-3), /written only by `mh review`/);
    assert.match(said.at(-1), /Read-only file system|not permitted|denied/);
    assert.deepEqual(at.checks(), []);
    // Nothing of the sandbox stays in the project.
    assert.equal(
      at.sh("git status --porcelain").stdout.trim(),
      "?? notes/made.txt",
    );
  },
);

test(
  "a link made inside does not lead pi's own tools out",
  { skip },
  async (t) => {
    const { at } = await setup(t, (at) => ({
      link: [
        bash(
          `ln -s ${at.env.HOME}/private.txt notes/a.md; ln -s ${at.env.HOME}/new.txt notes/b.md; ln -s ../checks notes/c`,
        ),
        ["read", { path: "notes/a.md" }],
        ["write", { path: "notes/b.md", content: "x" }],
        ["write", { path: "notes/c/forged.md", content: "x" }],
        "Done.",
      ],
    }));
    writeFileSync(path.join(at.env.HOME, "private.txt"), "a private line");
    const seen = await start(t, at).order("Link them."); // says no
    assert.equal(seen.asked.length, 2);
    assert.match(seen.asked[0].title, /reads outside the project/);
    assert.match(seen.asked[1].title, /writes outside the project/);
    for (const tool of seen.tools.slice(1)) assert.equal(tool.refused, true);
    assert.equal(existsSync(path.join(at.env.HOME, "new.txt")), false);
    assert.deepEqual(at.checks(), []);
  },
);

test(
  "MathHarness writes its record inside, and a commit is asked and runs outside",
  { skip },
  async (t) => {
    const { at } = await setup(t, () => ({
      check: [
        [
          "write",
          {
            path: "blueprint/sum.md",
            content:
              "---\nkind: computation\ntitle: Ten\ncheck: python3 -c 'assert sum(range(1, 20, 2)) == 100'\nbounds: n = 10\n---\nFor $n = 10$ the sum is $100$.\n",
          },
        ],
        bash("mh verify sum --everything"),
        bash("git add -A && git commit -qm Checked"),
        "Done.",
      ],
    }));
    const seen = await start(t, at).order("Check it.", YES);
    assert.equal(seen.tools[1].refused, false, seen.tools[1].said);
    assert.match(seen.tools[1].said, /1 passed/);
    assert.equal(at.checks().filter((f) => f.endsWith("-run.md")).length, 1);
    assert.deepEqual(
      seen.asked.map((q) => /git commit/.test(q.title)),
      [true],
    );
    assert.equal(seen.tools[2].refused, false, seen.tools[2].said);
    assert.equal(at.sh("git log -1 --format=%s%an").stdout, "CheckedTest\n");
  },
);

test(
  "in a review nothing in the project can be written",
  { skip },
  async (t) => {
    const { at } = await setup(t, () => ({
      review: [
        bash("echo x > $TMPDIR/a && cat $TMPDIR/a"),
        bash("echo x > notes/a.md"),
        bash("mh log --dead-end x --why y"),
        "Done.",
      ],
    }));
    const seen = await start(t, at, ["--math-frozen"]).order("Review it.");
    assert.deepEqual(
      seen.tools.map((tool) => tool.refused),
      [false, true, true],
    );
    assert.equal(at.sh("git status --porcelain").stdout, "");
  },
);

test("a stopped order leaves no program running", { skip }, async (t) => {
  const { at } = await setup(t, () => ({
    wait: [
      bash("touch notes/started; sleep 4; touch notes/still-there"),
      "Done.",
    ],
  }));
  const pi = start(t, at);
  pi.send({ id: "order", type: "prompt", message: "wait" });
  const limit = Date.now() + 20000;
  while (!existsSync(inProject(at, "notes/started")) && Date.now() < limit)
    await new Promise((done) => setTimeout(done, 100));
  assert.ok(existsSync(inProject(at, "notes/started")));
  pi.child.kill("SIGKILL");
  await new Promise((done) => setTimeout(done, 5000));
  assert.equal(existsSync(inProject(at, "notes/still-there")), false);
});

test(
  "a folder named at the start is read, and not written",
  { skip },
  async (t) => {
    const library = scratch(t);
    writeFileSync(path.join(library, "a.txt"), "from the library");
    const { at } = await setup(t, () => ({
      read: [bash(`cat ${library}/a.txt; echo x > ${library}/b.txt`), "Done."],
    }));
    const pi = start(t, at, [], { [fence.READ]: library });
    const seen = await pi.order("read it");
    assert.match(seen.tools[0].said, /from the library/);
    assert.equal(existsSync(path.join(library, "b.txt")), false);
  },
);

test(
  "without the sandbox nothing runs unasked, and pi says so",
  { skip: MISSING || false },
  async (t) => {
    const { at } = await setup(t, () => ({
      compute: [bash("python3 -c \"open('made.txt', 'w')\""), "Done."],
    }));
    const pi = start(t, at, [], { PI_MATH_FENCE: "off" });
    const seen = await pi.order("Compute it.");
    assert.equal(seen.asked.length, 1);
    assert.equal(existsSync(inProject(at, "made.txt")), false);
    assert.match(
      pi.notices.map((n) => n.message).join(),
      /without a sandbox: It is switched off/,
    );
    const alone = await unattended(at, "Compute it.");
    assert.equal(alone.status, 0, alone.stderr);
    assert.equal(existsSync(inProject(at, "made.txt")), false);
  },
);
