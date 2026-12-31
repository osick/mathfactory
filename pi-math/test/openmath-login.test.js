// The provider as pi.math registers it, without pi around it: what cannot be driven from outside pi, above all a
// second key given in the same run. Needs pi's packages (npm install), not mh.

import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { PACKAGE } from "./bench.js";
import { platform } from "./platform.js";

const skip = existsSync(path.join(PACKAGE, "node_modules", "@earendil-works"))
  ? false
  : "pi is not installed (npm install in pi-math/)";

/** pi.math's provider and the notices it gives, with the stand-in as the platform. */
async function registered(t, standIn) {
  const { default: extension } = await import("../extensions/math.ts");
  const before = process.env.PI_MATH_OPENMATH;
  process.env.PI_MATH_OPENMATH = standIn.base;
  t.after(() => {
    if (before === undefined) delete process.env.PI_MATH_OPENMATH;
    else process.env.PI_MATH_OPENMATH = before;
  });
  const handlers = {};
  let provider;
  extension({
    registerFlag() {},
    registerTool() {},
    getFlag: () => "",
    registerProvider: (given) => (provider = given),
    on: (name, handler) => (handlers[name] = handler),
  });
  const notices = [];
  await handlers.session_start(
    { reason: "new" },
    {
      cwd: "/",
      hasUI: true,
      ui: { notify: (message) => notices.push(message) },
    },
  );
  const refresh = (key) =>
    provider
      .refreshModels({
        credential: { type: "api_key", key },
        allowNetwork: true,
        signal: new AbortController().signal,
        publish: async ({ update }) => (update?.(), true),
      })
      .catch((error) => error);
  return { notices, refresh };
}

test(
  "a second key that is refused is said too, the same one only once",
  { skip },
  async (t) => {
    const standIn = await platform({ refuse: true });
    t.after(() => standIn.close());
    const { notices, refresh } = await registered(t, standIn);
    await refresh("made-up-stored");
    await refresh("made-up-stored");
    assert.equal(notices.length, 1);
    await refresh("made-up-second");
    assert.equal(notices.length, 2);
    assert.match(notices[1], /refused the key/);
    assert.doesNotMatch(notices.join(" "), /made-up/);
  },
);
