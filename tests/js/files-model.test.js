"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const model = require("../../src/mathfactory/static/files-model.js");

test("languages and kinds by file name", () => {
  assert.equal(model.language("blueprint/main.md"), "markdown");
  assert.equal(model.language("lean/ErdosStraus/Elementary.lean"), "lean");
  assert.equal(model.language("code/search.py"), "python");
  assert.equal(model.language("paper/main.tex"), "stex");
  assert.equal(model.language("mh.toml"), "toml");
  assert.equal(model.language("lean/lean-toolchain"), null);
  assert.equal(model.language("journal/runs.jsonl"), null);
  assert.equal(model.language("README"), null);
  assert.equal(model.kind("journal/runs.jsonl"), "JSON lines");
  assert.equal(model.kind("lean/A.lean"), "Lean 4");
  assert.equal(model.kind("x.unknown"), "Text");
  assert.ok(model.readable("PROBLEM.md"));
  assert.ok(!model.readable("lean/A.lean"));
  assert.equal(model.extension(".gitignore"), "");
});

test("the tree puts folders first and counts changes below a folder", () => {
  const tree = model.tree([
    { path: "README.md", state: "" },
    { path: "blueprint/b.md", state: "M" },
    { path: "blueprint/a.md", state: "" },
    { path: "lean/X/Y.lean", state: "U" },
    { path: "AGENTS.md", state: "" },
  ]);
  assert.deepEqual(
    tree.folders.map((f) => f.name),
    ["blueprint", "lean"],
  );
  assert.deepEqual(
    tree.files.map((f) => f.name),
    ["AGENTS.md", "README.md"],
  );
  assert.deepEqual(
    tree.folders[0].files.map((f) => f.name),
    ["a.md", "b.md"],
  );
  assert.equal(tree.folders[1].folders[0].path, "lean/X");
  assert.equal(model.changed(tree), 2);
  assert.equal(model.changed(tree.folders[1]), 1);
});

test("search: names first, then paths, then letters in order", () => {
  const entries = [
    "journal/seven-elementary-statements.md",
    "lean/ErdosStraus/Elementary.lean",
    "notes/elementary/x.md",
    "blueprint/three-mod-four.md",
  ].map((path) => ({ path }));
  assert.equal(model.rank("Elementary.lean", entries[1].path), 0);
  assert.equal(model.rank("elementary", "notes/elementary/x.md"), 1);
  assert.equal(model.rank("tmf", "blueprint/three-mod-four.md"), 2);
  assert.equal(model.rank("zzz", "blueprint/three-mod-four.md"), -1);
  assert.deepEqual(
    model.search("elementary", entries).map((e) => e.path),
    [
      "journal/seven-elementary-statements.md",
      "lean/ErdosStraus/Elementary.lean",
      "notes/elementary/x.md",
    ],
  );
  assert.equal(model.search("e", entries, 2).length, 2);
  assert.ok(model.matches("tmf", "three-mod-four"));
  assert.ok(!model.matches("ftm", "three-mod-four"));
});

test("front matter is read as plain fields", () => {
  const [meta, body] = model.frontMatter(
    '---\nkind: lemma\ntitle: "Odd n"\nnodes:\n  - a\n---\nBody $x$.\n',
  );
  assert.deepEqual(meta, { kind: "lemma", title: "Odd n" });
  assert.equal(body, "Body $x$.\n");
  assert.deepEqual(model.frontMatter("No front matter"), [
    {},
    "No front matter",
  ]);
});

test("Lean declarations and the statements that name them", () => {
  const text = [
    "namespace ErdosStraus",
    "/-- doc -/",
    "theorem even (n : Nat) : Solvable n := by",
    "  omega",
    "private lemma helper : True := trivial",
    "@[simp] def Solvable (n : Nat) : Prop := True",
    "noncomputable abbrev f := 1",
    "  theorem indented : True := trivial",
  ].join("\n");
  assert.deepEqual(
    model.declarations(text).map((d) => [d.keyword, d.name, d.line]),
    [
      ["theorem", "even", 3],
      ["lemma", "helper", 5],
      ["def", "Solvable", 6],
      ["abbrev", "f", 7],
    ],
  );
  const nodes = [
    { id: "even", file: "blueprint/even.md", lean: ["ErdosStraus.even"] },
    {
      id: "solvable",
      file: "blueprint/solvable.md",
      lean: ["ErdosStraus.Solvable"],
    },
    { id: "main", file: "blueprint/main.md" },
  ];
  assert.equal(model.statementOf(nodes, "blueprint/main.md").id, "main");
  assert.equal(model.statementOf(nodes, "notes/x.md"), null);
  assert.deepEqual(
    model.statementsFor(nodes, "even").map((n) => n.id),
    ["even"],
  );
  assert.deepEqual(
    model.statementsFor(nodes, "ErdosStraus.Solvable").map((n) => n.id),
    ["solvable"],
  );
  assert.deepEqual(model.statementsFor(nodes, "odd"), []);
});

test("checks of all statements, newest first, and their filters", () => {
  const nodes = [
    {
      id: "a",
      title: "A",
      checks: [
        {
          kind: "lean",
          verdict: "pass",
          by: "mh verify",
          at: "2026-11-02",
          current: true,
          file: "checks/a/1.md",
        },
        {
          kind: "review",
          verdict: "fail",
          by: "referee",
          at: "2026-11-03",
          current: false,
          file: "checks/a/2.md",
        },
      ],
    },
    {
      id: "b",
      checks: [
        {
          kind: "lean",
          verdict: "pass",
          by: "mh verify",
          at: "2026-11-01",
          current: false,
        },
      ],
    },
    { id: "c" },
  ];
  const all = model.checks(nodes);
  assert.deepEqual(
    all.map((c) => c.file ?? c.statement),
    ["checks/a/2.md", "checks/a/1.md", "b"],
  );
  assert.equal(all[2].title, "b");
  const ids = (by) => model.filterChecks(all, by).map((c) => c.at);
  assert.deepEqual(ids({ kind: "lean" }), ["2026-11-02", "2026-11-01"]);
  assert.deepEqual(ids({ verdict: "fail" }), ["2026-11-03"]);
  assert.deepEqual(ids({ statement: "b" }), ["2026-11-01"]);
  assert.deepEqual(ids({ seal: "current" }), ["2026-11-02"]);
  assert.deepEqual(ids({ seal: "old" }), ["2026-11-03", "2026-11-01"]);
  assert.deepEqual(ids({ query: "REFEREE" }), ["2026-11-03"]);
  assert.deepEqual(ids({}), ["2026-11-03", "2026-11-02", "2026-11-01"]);
});

test("HTML comments leave Markdown, but not code", () => {
  const w = model.withoutComments;
  assert.equal(w("A <!-- prompt --> B"), "A  B");
  assert.equal(
    w(
      "The question\n\n<!-- In your own words,\nas to a colleague. -->\n\nText",
    ),
    "The question\n\n\n\nText",
  );
  assert.equal(
    w("```html\n<!-- kept -->\n```\nx"),
    "```html\n<!-- kept -->\n```\nx",
  );
  assert.equal(w("Use `<!-- -->` here"), "Use `<!-- -->` here");
  assert.equal(
    w("~~~\n<!-- a -->\n~~~\n<!-- b -->c"),
    "~~~\n<!-- a -->\n~~~\nc",
  );
  // An unclosed comment is left as it is.
  assert.equal(w("a <!-- open\nb"), "a <!-- open\nb");
  assert.equal(w(""), "");
});
