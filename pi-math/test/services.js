// Stand-ins for arXiv, zbMATH Open and the OEIS, for tests: one address on this computer that answers from the
// files in fixtures/. No service is asked. A search word chooses the answer: "nothing" finds nothing, "down" is a
// broken service (502), "page" is a web page where a result list should be, "silent" never answers.
// One made-up paper has a web version (2404.99901v3); the other has none, only a PDF (math/0699901v2).

import { readFileSync } from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.join(
  path.dirname(fileURLToPath(import.meta.url)),
  "fixtures",
);
const fixture = (name) => readFileSync(path.join(here, name), "utf8");
/** Not a real PDF: the first bytes of one, then bytes that are no text. */
export const PDF = Buffer.concat([
  Buffer.from("%PDF-1.4\n% a made-up file\n"),
  Buffer.from([0xff, 0xfe, 0x00, 0x80, 0x0a]),
]);
const PAGE =
  "<!DOCTYPE HTML><html><head><title>502 Proxy Error</title></head><body>Proxy Error</body></html>";

/** @returns {Promise<{ env: Record<string, string>, requests: { url: string, headers: object }[], close: () => Promise<void> }>} */
export async function services() {
  const requests = [];
  const server = http.createServer((request, response) => {
    requests.push({ url: request.url, headers: request.headers });
    const url = new URL(request.url, "http://stand-in");
    const words = ["search_query", "search_string", "q"]
      .map((name) => url.searchParams.get(name) ?? "")
      .join(" ");
    const send = (status, type, body) => {
      response.writeHead(status, { "Content-Type": type });
      response.end(body);
    };
    if (/silent/.test(words)) return undefined;
    if (/down/.test(words)) return send(502, "text/html", PAGE);
    if (/page/.test(words)) return send(200, "text/html", PAGE);

    if (url.pathname === "/arxiv/api/query") {
      const feed = fixture("arxiv-search.xml");
      const id = url.searchParams.get("id_list");
      if (id === "1234.5678")
        return send(400, "application/atom+xml", fixture("arxiv-error.xml"));
      if (id) {
        const entry = (feed.match(/<entry>[\s\S]*?<\/entry>/g) ?? []).find(
          (text) => text.includes(`/abs/${id}`),
        );
        return send(
          200,
          "application/atom+xml",
          entry
            ? feed.replace(/<entry>[\s\S]*<\/entry>/, entry)
            : fixture("arxiv-none.xml"),
        );
      }
      return send(
        200,
        "application/atom+xml",
        /nothing/.test(words) ? fixture("arxiv-none.xml") : feed,
      );
    }
    if (url.pathname === "/arxiv/html/2404.99901v3")
      return send(200, "text/html; charset=utf-8", fixture("arxiv-paper.html"));
    if (url.pathname.startsWith("/arxiv/html/"))
      return send(404, "text/html", "<html><title>404</title></html>");
    if (url.pathname === "/arxiv/pdf/math/0699901v2")
      return send(200, "application/pdf", PDF);
    if (url.pathname === "/zbmath/v1/document/_search")
      return /nothing/.test(words)
        ? send(404, "application/json", fixture("zbmath-none.json"))
        : send(200, "application/json", fixture("zbmath-search.json"));
    if (url.pathname.startsWith("/zbmath/v1/document/"))
      return url.pathname.endsWith("/7099901")
        ? send(200, "application/json", fixture("zbmath-document.json"))
        : send(404, "application/json", fixture("zbmath-none.json"));
    if (url.pathname === "/oeis/search") {
      const all = JSON.parse(fixture("oeis-search.json"));
      const id = /^id:A0*(\d+)$/.exec(url.searchParams.get("q") ?? "")?.[1];
      const found = id
        ? all.filter((entry) => String(entry.number) === id)
        : /nothing/.test(words)
          ? []
          : all;
      return send(
        200,
        "application/json",
        found.length ? JSON.stringify(found) : fixture("oeis-none.json"),
      );
    }
    return send(404, "text/plain", "no such stand-in");
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const at = `http://127.0.0.1:${server.address().port}`;
  return {
    env: {
      PI_MATH_ARXIV: `${at}/arxiv`,
      PI_MATH_ZBMATH: `${at}/zbmath`,
      PI_MATH_OEIS: `${at}/oeis`,
    },
    requests,
    close: () =>
      new Promise((resolve) => {
        server.closeAllConnections();
        server.close(resolve);
      }),
  };
}
