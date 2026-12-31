"use strict";
// Build the website from docs/site/ (start page, style) and docs/guide/ (all
// other pages, in the order of its README). See docs/dev/website.md.
//
//     node tools/site.js [output folder]
//
// No dependency: markdown-it is the copy the program ships. Nothing is put
// online here.
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.join(__dirname, "..");
const GUIDE = path.join(ROOT, "docs/guide");
const SITE = path.join(ROOT, "docs/site");
const markdownit = require(
  path.join(ROOT, "src/mathfactory/static/markdown-it/markdown-it.min.js"),
);

// The heading's address as GitHub makes it, so links work in both places.
const slug = (text) =>
  text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}_\- ]/gu, "")
    .replace(/ /g, "-");
const escape = (text) =>
  text.replace(
    /[&<>"]/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c],
  );
// README.md is the list of all pages.
const target = (name) => (name === "README.md" ? "pages.md" : name);
const html = (name) => target(name).replace(/\.md$/, ".html");

function render(source) {
  const md = markdownit({ html: false, linkify: false });
  const tokens = md.parse(source, {});
  let title = "";
  const first = { lead: "" };
  const seen = new Map();
  tokens.forEach((token, i) => {
    if (token.type === "heading_open") {
      const text = tokens[i + 1].children
        .filter((t) => t.type === "text" || t.type === "code_inline")
        .map((t) => t.content)
        .join("");
      if (token.tag === "h1" && !title) title = text;
      const base = slug(text);
      const n = seen.get(base) || 0;
      seen.set(base, n + 1);
      token.attrSet("id", n ? `${base}-${n}` : base);
    }
    for (const child of token.children || []) {
      if (child.type !== "link_open") continue;
      const href = child.attrGet("href");
      if (/^[a-z]+:/.test(href)) continue;
      const [file, anchor] = href.split("#");
      child.attrSet(
        "href",
        (file ? html(file) : "") + (anchor ? "#" + anchor : ""),
      );
    }
  });
  // The first line of links is for readers on GitHub; the site has a menu.
  const open = tokens.findIndex(
    (t) =>
      t.type === "paragraph_open" &&
      tokens[tokens.indexOf(t) + 1].content.startsWith("[All pages]"),
  );
  if (open >= 0) tokens.splice(open, 3);
  const paragraph = tokens.findIndex((t) => t.type === "paragraph_open");
  if (paragraph >= 0)
    first.lead = (tokens[paragraph + 1].children || [])
      .map((t) => t.content)
      .join("");
  return {
    title,
    description: first.lead,
    body: md.renderer.render(tokens, md.options, {}),
  };
}

// The pages in the order of the list, under its headings.
function contents() {
  const groups = [];
  for (const line of fs
    .readFileSync(path.join(GUIDE, "README.md"), "utf8")
    .split("\n")) {
    const group = line.match(/^\*\*(.+)\*\*$/);
    const page = line.match(/^\d+\. \[([^\]]+)\]\(([^)]+\.md)\)/);
    if (group) groups.push({ name: group[1], pages: [] });
    if (page) groups.at(-1).pages.push({ name: page[1], file: page[2] });
  }
  return groups;
}

function menu(groups, here) {
  return groups
    .map(
      (g) =>
        `<h2>${escape(g.name)}</h2>\n<ul>\n` +
        g.pages
          .map(
            (p) =>
              `<li><a href="${html(p.file)}"${p.file === here ? ' aria-current="page"' : ""}>${escape(p.name)}</a></li>`,
          )
          .join("\n") +
        "\n</ul>",
    )
    .join("\n");
}

function page(groups, file, found) {
  const flat = groups.flatMap((g) => g.pages);
  const at = flat.findIndex((p) => p.file === file);
  const step = (p, word) =>
    p
      ? `<a href="${html(p.file)}">${word}: ${escape(p.name)}</a>`
      : "<span></span>";
  const around =
    at < 0
      ? ""
      : `<nav class="around" aria-label="Next page">${step(flat[at - 1], "Before")}${step(flat[at + 1], "Next")}</nav>`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escape(found.title)} · Math Factory</title>
<meta name="description" content="${escape(found.description)}">
<link rel="icon" href="mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.css">
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="top">
<a class="brand" href="index.html"><img src="mark.svg" alt="" width="28" height="28">Math Factory</a>
<nav aria-label="Site"><a href="install.html">Install</a><a href="pages.html">Guide</a><a href="https://github.com/osick/mathfactory">GitHub</a></nav>
</header>
<div class="book">
<details class="menu" open><summary>All pages</summary><nav aria-label="Guide">
${menu(groups, file)}
</nav></details>
<main id="content">
${found.body}${around}
</main>
</div>
<footer>Math Factory is free software under the Apache License 2.0.</footer>
</body>
</html>
`;
}

// Every link and picture inside the site must lead somewhere.
function broken(folder) {
  const names = fs.readdirSync(folder).filter((n) => n.endsWith(".html"));
  const pages = new Map(
    names.map((n) => [n, fs.readFileSync(path.join(folder, n), "utf8")]),
  );
  const found = [];
  for (const [name, text] of pages)
    for (const [, link] of text.matchAll(/(?:href|src|poster)="([^"]*)"/g)) {
      if (/^https:/.test(link)) continue;
      const [file, anchor] = link.split("#");
      const there = file || name;
      if (!fs.existsSync(path.join(folder, there)))
        found.push(`${name}: ${link}`);
      else if (anchor && !pages.get(there)?.includes(`id="${anchor}"`))
        found.push(`${name}: ${link}`);
    }
  return found;
}

function build(out) {
  const groups = contents();
  const listed = groups.flatMap((g) => g.pages.map((p) => p.file));
  const files = fs.readdirSync(GUIDE).filter((n) => n.endsWith(".md"));
  const unlisted = files.filter(
    (f) => f !== "README.md" && !listed.includes(f),
  );
  if (unlisted.length)
    throw Error("Not in docs/guide/README.md: " + unlisted.join(", "));
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(out, { recursive: true });
  fs.cpSync(SITE, out, { recursive: true });
  fs.cpSync(path.join(GUIDE, "images"), path.join(out, "images"), {
    recursive: true,
  });
  for (const file of files)
    fs.writeFileSync(
      path.join(out, html(file)),
      page(
        groups,
        file,
        render(fs.readFileSync(path.join(GUIDE, file), "utf8")),
      ),
    );
  const wrong = broken(out);
  if (wrong.length)
    throw Error("Links that lead nowhere:\n" + wrong.join("\n"));
  return files.length + 1;
}

module.exports = { slug, render, contents, broken, build };

if (require.main === module) {
  const out = path.resolve(process.argv[2] || path.join(ROOT, "dist/site"));
  // The folder is replaced: only an empty one, or an earlier build.
  if (
    fs.existsSync(out) &&
    fs.readdirSync(out).length &&
    !fs.existsSync(path.join(out, "pages.html"))
  )
    throw Error("Not an earlier build, so it is left alone: " + out);
  console.log(build(out) + " pages in " + out);
}
