"use strict";
// The website is built from the user pages (tools/site.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const site = require("../../tools/site.js");

test("headings get the addresses GitHub gives them", () => {
  assert.equal(
    site.slug("Projects from other people"),
    "projects-from-other-people",
  );
  const { title, body } = site.render(
    "# A\n\n## `mh` & you\n\n## `mh` & you\n",
  );
  assert.equal(title, "A");
  assert.match(body, /id="mh--you"/);
  assert.match(body, /id="mh--you-1"/);
});

test("links between pages lead to the pages of the site", () => {
  const { body, description } = site.render(
    "# A\n\n[All pages](README.md) · x\n\nFirst *words*.\n\n" +
      "[a](partner.md#ask) [b](README.md) [c](https://x.org/a.md) <b>raw</b>\n",
  );
  assert.match(body, /href="partner.html#ask"/);
  assert.match(body, /href="pages.html"/);
  assert.match(body, /href="https:\/\/x.org\/a.md"/);
  assert.doesNotMatch(body, /All pages|<b>/);
  assert.equal(description, "First words.");
});

test("the whole site is built, and a link to nowhere is found", () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "site-"));
  try {
    const guide = path.join(__dirname, "../../docs/guide");
    const pages = fs.readdirSync(guide).filter((n) => n.endsWith(".md"));
    assert.equal(site.build(out), pages.length + 1);
    for (const name of fs.readdirSync(out).filter((n) => n.endsWith(".html"))) {
      const text = fs.readFileSync(path.join(out, name), "utf8");
      // Nothing is loaded from another server, and no script runs.
      assert.doesNotMatch(text, /<script|src="https?:|<link[^>]+https?:/, name);
      assert.match(text, /<title>[^<]+<\/title>/, name);
    }
    assert.deepEqual(site.broken(out), []);
    fs.writeFileSync(
      path.join(out, "bad.html"),
      '<a href="none.html"></a><a href="install.html#none"></a>',
    );
    assert.equal(site.broken(out).length, 2);
  } finally {
    fs.rmSync(out, { recursive: true });
  }
});
