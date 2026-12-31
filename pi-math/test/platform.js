// A stand-in for the Open Math platform, for tests: one address on this computer. The list of models is the example
// of the platform's public guide (fixtures/openmath-models.json), wrapped as the platform wrapped it on 23 December 2026. Everything else here is made up: the keys, the
// words of a refusal, the page, and every answer of a model, which comes from a script (scripted-model.js).

import { readFileSync } from "node:fs";
import http from "node:http";
import { answering } from "./scripted-model.js";

export const EXAMPLE = JSON.parse(
  readFileSync(
    new URL("./fixtures/openmath-models.json", import.meta.url),
    "utf8",
  ),
);

/**
 * @param {{ list?: { id: string }[], key?: string, refuse?: boolean, page?: boolean, plans?: Record<string, any[]> }} options
 *   the list it gives; the one key it takes; `refuse` refuses every key; `page` answers with a web page where the
 *   list should be; the script of its models
 * @returns {Promise<{ base: string, asked: { method: string, url: string, key: string | null }[],
 *   requests: object[], down: () => Promise<void>, close: () => Promise<void> }>} `down` stops it and keeps `asked`
 */
export async function platform({
  list = EXAMPLE,
  key = "made-up-env",
  refuse = false,
  page = false,
  plans = {},
} = {}) {
  const asked = [];
  const requests = [];
  const answer = answering(plans, requests);
  const server = http.createServer((request, response) => {
    const bearer =
      /^Bearer (.*)$/.exec(request.headers.authorization ?? "")?.[1] ?? null;
    asked.push({ method: request.method, url: request.url, key: bearer });
    const send = (status, type, body) => {
      response.writeHead(status, { "Content-Type": type });
      response.end(body);
    };
    if (page)
      return send(200, "text/html", "<html>Sign in to the network</html>");
    if (refuse || bearer !== key)
      return send(
        401,
        "application/json",
        JSON.stringify({
          error: { message: `This key is not known: ${bearer}` },
        }),
      );
    if (request.method === "GET" && request.url === "/v1/models")
      return send(
        200,
        "application/json",
        JSON.stringify({
          object: "list",
          data: list,
          first_id: list[0]?.id ?? null,
          last_id: list.at(-1)?.id ?? null,
          has_more: false,
        }),
      );
    if (request.method === "POST" && request.url === "/v1/chat/completions")
      return answer(request, response);
    return send(404, "text/plain", "no such stand-in");
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const down = () =>
    new Promise((resolve) => {
      server.closeAllConnections();
      server.close(() => resolve());
    });
  return {
    base: `http://127.0.0.1:${server.address().port}/v1`,
    asked,
    requests,
    down,
    close: down,
  };
}
