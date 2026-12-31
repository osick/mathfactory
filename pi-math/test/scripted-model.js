// A stand-in for a model, for tests: an OpenAI-compatible address on this computer that answers from a script.
// No provider is called and nothing is paid. Each order is recognised by a word in it; the model then takes the
// order's steps one by one (a step is a tool call) and ends with the closing words.

import http from "node:http";

const said = (content) =>
  typeof content === "string"
    ? content
    : (content ?? []).map((part) => part.text ?? "").join(" ");

/**
 * What answers a request for a completion from a script. `platform.js` uses it too.
 * @param {Record<string, (string | [string, object])[]>} plans for a word in the order: its tool calls, then its
 *   closing words
 * @param {object[]} requests every request is added here
 * @returns {(request: http.IncomingMessage, response: http.ServerResponse) => void}
 */
export function answering(plans, requests) {
  return (request, response) => {
    let text = "";
    request.on("data", (chunk) => (text += chunk));
    request.on("end", () => {
      const body = JSON.parse(text);
      requests.push(body);
      const messages = body.messages;
      const last = messages.findLastIndex((m) => m.role === "user");
      const order = said(messages[last]?.content).toLowerCase();
      const plan = Object.entries(plans).find(([word]) =>
        order.includes(word),
      )?.[1] ?? ["I have no script for this order."];
      const done = messages.slice(last).filter((m) => m.role === "tool").length;
      const step = plan[Math.min(done, plan.length - 1)];
      response.writeHead(200, { "Content-Type": "text/event-stream" });
      const send = (delta, finish = null) =>
        response.write(
          `data: ${JSON.stringify({ id: "c", object: "chat.completion.chunk", created: 0, model: body.model, choices: [{ index: 0, delta, finish_reason: finish }] })}\n\n`,
        );
      if (typeof step === "string") {
        for (const word of step.split(" ")) send({ content: `${word} ` });
        send({}, "stop");
      } else {
        const [name, input] = step;
        send({
          tool_calls: [
            {
              index: 0,
              id: `call_${requests.length}`,
              type: "function",
              function: { name, arguments: JSON.stringify(input) },
            },
          ],
        });
        send({}, "tool_calls");
      }
      response.end("data: [DONE]\n\n");
    });
  };
}

/**
 * @param {Record<string, (string | [string, object])[]>} plans as for `answering`
 * @returns {Promise<{ port: number, requests: object[], system: () => string, close: () => Promise<void> }>}
 */
export async function model(plans) {
  const requests = [];
  const server = http.createServer(answering(plans, requests));
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  return {
    port: server.address().port,
    requests,
    /** The instructions the agent program sent with its first request. */
    system: () =>
      said(
        requests[0]?.messages.find(
          (m) => m.role === "system" || m.role === "developer",
        )?.content,
      ),
    close: () => new Promise((resolve) => server.close(resolve)),
  };
}
