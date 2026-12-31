// The Open Math part without pi: how the platform's list is read, which key and address are used, and what is
// said when it fails. The list is the example of the platform's public guide; every key here is made up.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import http from "node:http";
import { test } from "node:test";
import * as openmath from "../lib/openmath.js";

const EXAMPLE = JSON.parse(
  readFileSync(
    new URL("./fixtures/openmath-models.json", import.meta.url),
    "utf8",
  ),
);
const byId = (found, id) => found.find((model) => model.id === id);

test("the guide's example becomes ten models in pi's shape", () => {
  const found = openmath.models(EXAMPLE, "http://x/v1");
  assert.equal(found.length, 10);
  assert.deepEqual(found[0], {
    id: "deepseek/deepseek-v4.1-flash",
    name: "DeepSeek V4.1 Flash 1214",
    api: "openai-completions",
    provider: "openmath",
    baseUrl: "http://x/v1",
    reasoning: true,
    thinkingLevelMap: {
      off: null,
      minimal: null,
      low: "low",
      medium: null,
      high: "high",
      xhigh: null,
      max: "max",
    },
    input: ["text", "image"],
    cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
    contextWindow: 1048000,
    maxTokens: 16384,
  });
  assert.deepEqual(byId(found, "z-ai/glm-5.3").input, ["text"]);
  assert.equal(
    byId(found, "nvidia/nemotron-3-super-120b-a12b").contextWindow,
    262144,
  );
  assert.equal(openmath.first(found), "deepseek/deepseek-v4.1-flash");
});

test("the usual wrapping, missing fields, other types and doubles", () => {
  const found = openmath.models(
    {
      data: [
        { id: "a" },
        { name: "no id" },
        { id: "b", type: "embedding" },
        { id: "a", name: "again" },
        { id: "c", capabilities: { reasoning: true } },
        null,
      ],
    },
    "http://x/v1",
  );
  assert.deepEqual(
    found.map((m) => [
      m.id,
      m.name,
      m.contextWindow,
      m.reasoning,
      "thinkingLevelMap" in m,
    ]),
    [
      ["a", "a", 128000, false, false],
      ["c", "c", 128000, true, false],
    ],
  );
  assert.deepEqual(openmath.models([], "http://x/v1"), []);
  assert.equal(openmath.first([]), undefined);
});

test("what is no list of models is an error of its own", () => {
  // The last two are lists, but of nothing that could be used: the list from before must not give way to them.
  for (const answer of [
    null,
    "text",
    7,
    { error: "x" },
    { data: "x" },
    [{ model: "a" }],
    { data: [{ id: "b", type: "embedding" }] },
  ])
    assert.throws(
      () => openmath.models(answer, "http://x/v1"),
      (e) => e instanceof openmath.OpenMathError && e.kind === "odd",
    );
});

test("the address, its name on screen, and which key is used", () => {
  assert.equal(openmath.address({}), "https://os.openmathmodel.org/v1");
  assert.equal(
    openmath.address({ PI_MATH_OPENMATH: "http://127.0.0.1:4000/v1//" }),
    "http://127.0.0.1:4000/v1",
  );
  assert.equal(openmath.shown({}), "Open Math");
  assert.equal(
    openmath.shown({ PI_MATH_OPENMATH: "http://127.0.0.1:4000/v1" }),
    "Open Math at 127.0.0.1:4000",
  );
  assert.equal(
    openmath.key(" made-up-stored\n", { OPENMATHOS_API_KEY: "made-up-env" }),
    "made-up-stored",
  );
  assert.equal(
    openmath.key(undefined, { OPENMATHOS_API_KEY: " made-up-env " }),
    "made-up-env",
  );
  assert.equal(openmath.key("  ", { OPENMATHOS_API_KEY: "\n" }), undefined);
  assert.equal(
    openmath.key(undefined, {
      OPENMATHMODEL_PLATFORM_TOKEN: "made-up-platform",
    }),
    undefined,
  );
});

/** A small platform for one test: `answer` handles each request; what was asked is kept. */
async function serve(t, answer) {
  const seen = [];
  const server = http.createServer((request, response) => {
    seen.push({
      method: request.method,
      url: request.url,
      authorization: request.headers.authorization,
    });
    answer(response, request);
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const close = () =>
    new Promise((resolve) => {
      server.closeAllConnections();
      server.close(resolve);
    });
  t.after(close);
  return { base: `http://127.0.0.1:${server.address().port}/v1`, seen, close };
}
const reply = (status, type, body) => (response) => {
  response.writeHead(status, { "Content-Type": type });
  response.end(body);
};
/** The error a request for the list ends with. */
const failure = (options) =>
  openmath.list("made-up-env", options).then(
    () => assert.fail("a list came"),
    (error) => error,
  );

test("the list is asked with the key, and only the list", async (t) => {
  const { base, seen } = await serve(
    t,
    reply(200, "application/json", JSON.stringify(EXAMPLE)),
  );
  const found = await openmath.list("made-up-env", { base });
  assert.deepEqual(found, openmath.models(EXAMPLE, base));
  assert.equal(found.length, 10);
  assert.deepEqual(seen, [
    {
      method: "GET",
      url: "/v1/models",
      authorization: "Bearer made-up-env",
    },
  ]);
});

test("a refused key", async (t) => {
  for (const status of [401, 403]) {
    const { base } = await serve(t, (response, request) =>
      reply(
        status,
        "application/json",
        JSON.stringify({ error: `no: ${request.headers.authorization}` }),
      )(response),
    );
    const error = await failure({ base });
    assert.ok(error instanceof openmath.OpenMathError);
    assert.equal(error.kind, "refused");
    assert.doesNotMatch(error.message, /made-up-env/);
    assert.doesNotMatch(openmath.failed(error, true), /made-up-env/);
  }
});

test("a key that cannot be sent is not repeated in the error", async (t) => {
  const { base, seen } = await serve(t, reply(200, "application/json", "[]"));
  const error = await openmath.list("made-up\nenv", { base }).then(
    () => assert.fail("a list came"),
    (caught) => caught,
  );
  assert.ok(error instanceof openmath.OpenMathError);
  assert.equal(error.kind, "refused");
  assert.doesNotMatch(`${error.stack} ${error.cause}`, /made-up/);
  assert.deepEqual(seen, []);
});

test("a platform that does not answer", async (t) => {
  const gone = await serve(t, () => {});
  await gone.close();
  const broken = await serve(t, reply(500, "text/plain", "made-up-env"));
  const silent = await serve(t, () => {});
  for (const options of [
    { base: gone.base },
    { base: broken.base },
    { base: silent.base, timeout: 300 },
  ]) {
    const error = await failure(options);
    assert.ok(error instanceof openmath.OpenMathError);
    assert.equal(error.kind, "silent");
    assert.doesNotMatch(error.message, /made-up-env/);
  }
});

test("an abort from outside is no failure of the platform", async (t) => {
  const { base } = await serve(t, () => {});
  const outside = new AbortController();
  setTimeout(() => outside.abort(), 100);
  const error = await failure({ base, signal: outside.signal });
  assert.equal(error instanceof openmath.OpenMathError, false);
  assert.equal(error.name, "AbortError");
});

test("a page instead of a list", async (t) => {
  const { base } = await serve(
    t,
    reply(200, "text/html", "<html>Sign in to the network</html>"),
  );
  const error = await failure({ base });
  assert.equal(error.kind, "odd");
  assert.doesNotMatch(error.message, /Sign in/);
  assert.doesNotMatch(openmath.failed(error, false), /Sign in/);
});

test("the notices", () => {
  const said = (kind, kept) =>
    openmath.failed(new openmath.OpenMathError(kind), kept);
  const words = {
    refused: [/Open Math/, /refused the key/, /\/login/],
    silent: [/Open Math/, /did not answer/],
    odd: [/Open Math/, /not a list of models/],
  };
  for (const [kind, wanted] of Object.entries(words)) {
    for (const kept of [true, false])
      for (const word of wanted) assert.match(said(kind, kept), word);
    assert.match(said(kind, true), /The list from before is used\.$/);
    assert.match(
      said(kind, false),
      /No Open Math model is offered until then\.$/,
    );
  }
  const names = [/openmath\/a\/b/, /other\/c/];
  for (const [why, word] of [
    ["key", /no key/],
    ["list", /did not answer/],
    ["refused", /refused the key/],
    ["early", /before it had found the key/],
  ])
    for (const wanted of [...names, word])
      assert.match(openmath.another("openmath/a/b", "other/c", why), wanted);
});

test("the key is taken out of whatever an error holds", () => {
  const secret = 'made-up\n"env"';
  const error = {
    stopReason: "error",
    errorMessage: `401: ${JSON.stringify({ error: `not known: ${secret}` })}`,
    diagnostics: [{ stack: `Bearer ${secret} is invalid`, status: 401 }],
    nothing: null,
  };
  const clean = openmath.without(error, secret);
  assert.doesNotMatch(JSON.stringify(clean), /made-up/);
  assert.match(clean.errorMessage, /^401: .*not known: \[the key\]/);
  assert.equal(clean.diagnostics[0].status, 401);
  assert.equal(clean.nothing, null);
  assert.deepEqual(openmath.without(error, undefined), error);
});
