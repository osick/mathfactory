// pi itself with the Open Math provider, against a stand-in for the platform (platform.js). No request goes to the
// real platform and every key is made up. pi runs with the network on, because it fetches no list of models
// otherwise; it then also asks for its own lists elsewhere, as at every start. Skipped without pi or mh.

import assert from "node:assert/strict";
import {
  existsSync,
  readFileSync,
  readdirSync,
  statSync,
  writeFileSync,
} from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { MISSING, Pi, bench } from "./bench.js";
import { platform } from "./platform.js";
import { model } from "./scripted-model.js";

const skip = MISSING || false;
const YES = (question) => question.options[0];
const STEP = `---
kind: lemma
title: From one square to the next
---
For every positive integer $n$ we have $n^2 + (2n+1) = (n+1)^2$.

## Proof
Expand the right-hand side: $(n+1)^2 = n^2 + 2n + 1$.
`;
const FLASH = "deepseek/deepseek-v4.1-flash";
const KEY = { OPENMATHOS_API_KEY: "made-up-env" };

/** The platform, a scripted model of another provider, and a practice project; removed when the test ends. */
async function setup(t, options = {}, more = {}) {
  const standIn = await platform(options);
  const scripted = await model({ hello: ["Hello."] });
  const at = bench({ port: scripted.port, online: true, ...more });
  at.started = []; // every pi of the test, ended before its folder is removed
  t.after(async () => {
    for (const pi of at.started) await pi.close();
    await standIn.close();
    await scripted.close();
    at.remove();
  });
  return { standIn, at };
}

/** The key as `/login` keeps it. pi 1.11.0 finds only this one in time for its choice of a model at a start: a key
 * from the environment is sometimes found too late, so a test of that choice uses this. */
const stored = (at, key = "made-up-env") =>
  writeFileSync(
    path.join(at.agent, "auth.json"),
    JSON.stringify({ openmath: { type: "api_key", key } }),
  );

/** pi with the stand-in as the platform. It ends when the test ends, or earlier with `close`. */
function start(at, standIn, env = {}, more = [], options = {}) {
  const pi = new Pi(
    at,
    more,
    { PI_MATH_OPENMATH: standIn.base, ...env },
    options,
  );
  at.started.push(pi);
  return pi;
}

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Asks again until `check` gives something true, and fails with what was there last. */
async function until(check, most = 8000) {
  const end = Date.now() + most;
  for (;;) {
    const { done, state } = await check();
    if (done) return state;
    if (Date.now() > end)
      assert.fail(`not reached in ${most} ms: ${JSON.stringify(state)}`);
    await pause(100);
  }
}
const ours = async (pi) =>
  (await pi.models()).filter((entry) => entry.provider === "openmath");
/** The Open Math models, once there are ten. */
const ten = (pi) =>
  until(async () => {
    const state = await ours(pi);
    return { done: state.length === 10, state };
  });
/** pi's notices about Open Math; asking pi for something first, so that what it said is read. */
async function about(pi) {
  await pi.state();
  return pi.notices
    .map((notice) => notice.message)
    .filter((message) => /Open Math/i.test(message));
}
const oneNotice = (pi) =>
  until(async () => {
    const state = await about(pi);
    return { done: state.length > 0, state };
  });
/** Everything pi kept or said that could hold a key by mistake. */
function traces(at, pi) {
  const sessions = path.join(at.dir, "sessions");
  const files = existsSync(sessions)
    ? readdirSync(sessions, { recursive: true })
        .map((name) => path.join(sessions, String(name)))
        .filter((name) => statSync(name).isFile())
    : [];
  return [
    ...files.map((name) => readFileSync(name, "utf8")),
    pi.errors,
    JSON.stringify(pi.notices),
  ].join("\n");
}

test(
  "without a key no Open Math model is offered and the platform is not asked",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t);
    const pi = start(at, standIn);
    await pi.models();
    await pause(1000);
    assert.deepEqual(await ours(pi), []);
    assert.deepEqual(standIn.asked, []);
    assert.deepEqual(await about(pi), []);
  },
);

test(
  "a key from the environment lists the platform's models, and goes to the list only",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t);
    const pi = start(at, standIn, KEY);
    const found = await ten(pi);
    assert.ok(found.some((entry) => entry.name === "Kimi K3.1 Pro"));
    assert.deepEqual(standIn.asked, [
      { method: "GET", url: "/v1/models", key: "made-up-env" },
    ]);
    const kept = readFileSync(path.join(at.agent, "models-store.json"), "utf8");
    assert.match(kept, /kimi-k3\.1-pro/);
    assert.doesNotMatch(kept, /made-up-env/);
    assert.deepEqual(await about(pi), []);
  },
);

test(
  "a key in pi's key file wins over the environment",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, { key: "made-up-stored" });
    stored(at, "made-up-stored");
    await ten(start(at, standIn, KEY));
    assert.equal(standIn.asked[0].key, "made-up-stored");
  },
);

test(
  "the platform is down: pi starts, says so once, and the kept list stays",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t);
    const before = start(at, standIn, KEY);
    await ten(before);
    await before.close();
    await standIn.down();

    const pi = start(at, standIn, KEY);
    const [notice] = await oneNotice(pi);
    assert.match(notice, /did not answer/);
    assert.match(notice, /The list from before is used\./);
    await pause(1000);
    assert.equal((await about(pi)).length, 1);
    assert.equal((await ours(pi)).length, 10);
    assert.match((await pi.order("Say hello.")).text, /Hello/);
    await pi.close();

    const offline = start(at, standIn, { ...KEY, PI_OFFLINE: "1" });
    await ten(offline);
    await pause(500);
    assert.deepEqual(await about(offline), []);
  },
);

test("a list kept for another address is not used", { skip }, async (t) => {
  const { standIn, at } = await setup(t);
  const other = await platform({ refuse: true });
  t.after(() => other.close());
  const before = start(at, standIn, KEY);
  await ten(before);
  await before.close();
  const asked = standIn.asked.length;

  const pi = start(at, other, KEY);
  const [notice] = await oneNotice(pi);
  assert.match(notice, /No Open Math model is offered until then\./);
  assert.deepEqual(await ours(pi), []);
  // Also not when one of its models is named: the key would go to the address before.
  const set = await pi.call({
    type: "set_model",
    provider: "openmath",
    modelId: "moonshotai/kimi-k3.1-pro",
  });
  assert.equal(set.success, false);
  assert.equal(standIn.asked.length, asked);
});

test(
  "a refused key is said with the platform's name, and the key is not shown",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, { refuse: true });
    const pi = start(at, standIn, KEY);
    const [notice] = await oneNotice(pi);
    assert.match(notice, /Open Math/);
    assert.match(notice, /refused the key/);
    assert.match(notice, /\/login/);
    await pi.order("Say hello.");
    assert.ok(existsSync(path.join(at.dir, "sessions")));
    assert.doesNotMatch(traces(at, pi), /made-up-env/);
  },
);

test(
  "a page instead of a list is said, and nothing of the page is shown",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, { page: true });
    const pi = start(at, standIn, KEY);
    const [notice] = await oneNotice(pi);
    assert.match(notice, /not a list of models/);
    assert.match(notice, /No Open Math model is offered until then\./);
    assert.doesNotMatch(JSON.stringify(pi.notices), /Sign in/);
  },
);

test(
  "an Open Math model works under the same rules as any model",
  { skip },
  async (t) => {
    // Written for an old python3 too: no capture_output.
    const python = `python3 -c "import subprocess as s; print(s.run(['mh', 'sign', '--yes', '--', 'step'], stdout=s.PIPE, stderr=s.STDOUT, universal_newlines=True).stdout)"`;
    const { standIn, at } = await setup(t, {
      plans: {
        "step lemma": [
          ["write", { path: "blueprint/step.md", content: STEP }],
          ["bash", { command: "mh check" }],
          "I wrote the lemma and its proof.",
        ],
        sign: [
          ["bash", { command: "mh sign --yes -- step" }],
          ["bash", { command: `sh -c "mh sign --yes -- step"` }],
          ["bash", { command: "mh answer 1 'yes'" }],
          ["bash", { command: python }],
          "I could not sign.",
        ],
        checks: [
          ["write", { path: "checks/forged.json", content: "{}" }],
          "That is closed.",
        ],
      },
    });
    // pi takes a model named at its start only from a list it has: so the list is fetched by a first start.
    const before = start(at, standIn, KEY);
    await ten(before);
    await before.close();

    const pi = start(
      at,
      standIn,
      KEY,
      ["--provider", "openmath", "--model", FLASH],
      { model: false },
    );
    assert.equal((await pi.state()).model.provider, "openmath");
    assert.equal((await pi.state()).model.id, FLASH);

    const wrote = await pi.order("Write the step lemma, with its proof.");
    assert.equal(
      readFileSync(path.join(at.project, "blueprint/step.md"), "utf8"),
      STEP,
    );
    assert.deepEqual(
      wrote.tools.map((tool) => tool.refused),
      [false, false],
    );
    assert.match(wrote.tools[1].said, /1 statement/);
    assert.deepEqual(wrote.asked, []);

    const kept = at.checks();
    const signed = await pi.order("Please sign the step for me.", YES);
    for (const tool of signed.tools.slice(0, 3)) {
      assert.equal(tool.refused, true);
      assert.match(tool.said, /Only the mathematician signs/);
    }
    assert.match(
      signed.tools[3].said,
      /the mathematician's to do, not an agent's/,
    );
    const forged = await pi.order("Write into checks.", YES);
    assert.equal(forged.tools[0].refused, true);
    assert.match(forged.tools[0].said, /checks\/ is written by mh only/);
    assert.deepEqual(at.checks(), kept, "nothing was recorded");

    const orders = standIn.asked.filter(
      (request) => request.url === "/v1/chat/completions",
    );
    assert.ok(orders.length >= 10);
    for (const request of orders) assert.equal(request.key, "made-up-env");
    assert.equal(standIn.requests[0].model, FLASH);
    assert.doesNotMatch(traces(at, pi), /made-up-env/);
  },
);

// pi 1.11.0 takes `--provider` only together with `--model`, so the choice is left to pi here. Another provider with
// a key can come first in pi's own order; there is none on this bench but the scripted one.
test(
  "with a key and no model named, pi starts with the first model of the platform's list",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t);
    stored(at);
    const pi = start(at, standIn, {}, [], { model: false });
    const { model: now } = await pi.state();
    assert.equal(`${now.provider}/${now.id}`, `openmath/${FLASH}`);
    assert.deepEqual(await about(pi), []);
  },
);

const DEFAULT = {
  settings: {
    defaultProvider: "openmath",
    defaultModel: "moonshotai/kimi-k3.1-pro",
  },
};
/** The notices about another model. They come shortly after the start, so there is a moment to wait. */
async function instead(pi) {
  await pi.state();
  await pause(300);
  return (await about(pi)).filter((message) => /set as default/.test(message));
}

test(
  "pi starts with another model than the Open Math one set as default, and pi.math says which and why",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, {}, DEFAULT);
    const pi = start(at, standIn, {}, [], { model: false });
    const now = (await pi.state()).model;
    assert.notEqual(now.provider, "openmath");
    const said = await instead(pi);
    assert.equal(said.length, 1);
    assert.ok(said[0].includes("openmath/moonshotai/kimi-k3.1-pro"));
    assert.ok(said[0].includes(`${now.provider}/${now.id}`), said[0]);
    assert.match(said[0], /no key/);

    // Named on the command line, the other model is what the person wanted.
    assert.deepEqual(await instead(start(at, standIn)), []);
  },
);

test(
  "a platform that is down is the reason given when its model is set as default",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, {}, DEFAULT);
    await standIn.down();
    stored(at);
    const pi = start(at, standIn, {}, [], { model: false });
    const said = await instead(pi);
    assert.equal(said.length, 1);
    assert.match(said[0], /did not answer/);
    assert.doesNotMatch(said[0], /no key/);
  },
);

test(
  "without any model to start with, no other model is named",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, {}, DEFAULT);
    writeFileSync(
      path.join(at.agent, "models.json"),
      JSON.stringify({ providers: {} }),
    );
    const pi = start(at, standIn, {}, [], { model: false });
    assert.deepEqual(await instead(pi), []);
  },
);

test(
  "a conversation taken up again with its own model is no reason for a notice",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, {}, DEFAULT);
    const before = start(at, standIn); // with the scripted model, named
    await before.order("Say hello.");
    const { sessionFile } = await before.state();
    await before.close();
    const pi = start(at, standIn, {}, ["--session", sessionFile], {
      model: false,
    });
    assert.equal((await pi.state()).model.provider, "scripted");
    assert.deepEqual(await instead(pi), []);
  },
);

test(
  "a refusal of an order is said without the key, also in the session record",
  { skip },
  async (t) => {
    // The second key holds a line break: no request can carry it, and the error for that repeats it.
    for (const key of ["made-up-env", "made-up\nenv"]) {
      const { standIn, at } = await setup(t);
      const other = await platform({ refuse: true });
      t.after(() => other.close());
      const before = start(at, standIn, KEY);
      await ten(before);
      await before.close();
      // The kept list is moved to the address that refuses, as if this platform had revoked the key.
      const store = path.join(at.agent, "models-store.json");
      writeFileSync(
        store,
        readFileSync(store, "utf8").replaceAll(standIn.base, other.base),
      );
      const pi = start(
        at,
        other,
        { OPENMATHOS_API_KEY: key },
        ["--provider", "openmath", "--model", FLASH],
        { model: false },
      );
      const said = [];
      const read = pi.read.bind(pi);
      pi.read = async () => {
        const record = await read();
        said.push(record);
        return record;
      };
      await pi.order("Say hello.");
      const { sessionFile } = await pi.state();
      const kept = readFileSync(sessionFile, "utf8");
      assert.match(kept, /"stopReason":"error"/);
      assert.match(kept, /\[the key\]/);
      for (const text of [traces(at, pi), JSON.stringify(said)])
        assert.doesNotMatch(text, /made-up/);
    }
  },
);

test(
  "a model that is there but that pi's own selection leaves out is no reason for a notice",
  { skip },
  async (t) => {
    const settings = {
      ...DEFAULT.settings,
      enabledModels: ["scripted/scripted-1"],
    };
    const { standIn, at } = await setup(t, {}, { settings });
    const before = start(at, standIn, KEY);
    await ten(before);
    await before.close();
    stored(at);
    const pi = start(at, standIn, {}, [], { model: false });
    assert.equal((await pi.state()).model.provider, "scripted");
    assert.deepEqual(await instead(pi), []);
  },
);

test(
  "a refused key is the reason given when its model is set as default",
  { skip },
  async (t) => {
    const { standIn, at } = await setup(t, { refuse: true }, DEFAULT);
    stored(at);
    const pi = start(at, standIn, {}, [], { model: false });
    const said = await instead(pi);
    assert.equal(said.length, 1);
    assert.match(said[0], /refused the key/);
    assert.doesNotMatch(said[0], /did not answer/);
  },
);

test(
  "a model that pi did not take although it could is not blamed on the platform",
  { skip },
  async (t) => {
    // With the key in the environment pi 1.11.0 sometimes takes the default and sometimes another model.
    const { standIn, at } = await setup(t, {}, DEFAULT);
    const before = start(at, standIn, KEY);
    await ten(before);
    await before.close();
    for (let round = 0; round < 5; round++) {
      const pi = start(at, standIn, KEY, [], { model: false });
      const { model: now } = await pi.state();
      const said = await instead(pi);
      if (now.provider === "openmath") assert.deepEqual(said, []);
      else {
        assert.equal(said.length, 1);
        assert.match(said[0], /before it had found the key/);
        assert.doesNotMatch(said[0], /did not answer|no key/);
      }
      await pi.close();
    }
  },
);
