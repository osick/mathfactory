"use strict";
// Pure helpers of the Files area (ADR 0018): no page and no CodeMirror, so the
// browser and the Node unit tests load the same file.

const filesModel = {
  extension(path) {
    const name = path.split("/").pop();
    const dot = name.lastIndexOf(".");
    return dot > 0 ? name.slice(dot + 1).toLowerCase() : "";
  },

  // The CodeMirror language for a file, by its name. Null: plain text.
  language(path) {
    const name = path.split("/").pop();
    const byName = { "lean-toolchain": null, Makefile: "shell" };
    if (name in byName) return byName[name];
    const byExtension = {
      md: "markdown",
      markdown: "markdown",
      lean: "lean",
      py: "python",
      json: "json",
      toml: "toml",
      tex: "stex",
      sty: "stex",
      cls: "stex",
      sh: "shell",
      bash: "shell",
      yml: "yaml",
      yaml: "yaml",
    };
    return byExtension[filesModel.extension(path)] ?? null;
  },

  kind(path) {
    const names = {
      markdown: "Markdown",
      lean: "Lean 4",
      python: "Python",
      json: "JSON",
      toml: "TOML",
      stex: "LaTeX",
      shell: "Shell",
      yaml: "YAML",
    };
    if (filesModel.extension(path) === "jsonl") return "JSON lines";
    return names[filesModel.language(path)] ?? "Text";
  },

  // Markdown is read rendered by default; everything else as source.
  readable(path) {
    return filesModel.language(path) === "markdown";
  },

  // Nested folders from the flat list: folders first, then files, by name.
  tree(entries) {
    const root = { name: "", path: "", folders: new Map(), files: [] };
    for (const entry of entries) {
      const parts = entry.path.split("/");
      let node = root;
      for (let i = 0; i < parts.length - 1; i++) {
        const path = parts.slice(0, i + 1).join("/");
        if (!node.folders.has(parts[i]))
          node.folders.set(parts[i], {
            name: parts[i],
            path,
            folders: new Map(),
            files: [],
          });
        node = node.folders.get(parts[i]);
      }
      node.files.push({ name: parts.at(-1), ...entry });
    }
    const finish = (node) => ({
      name: node.name,
      path: node.path,
      folders: [...node.folders.values()]
        .sort((a, b) => a.name.localeCompare(b.name))
        .map(finish),
      files: node.files.sort((a, b) => a.name.localeCompare(b.name)),
    });
    return finish(root);
  },

  // How many files below a folder are changed or new.
  changed(folder) {
    return (
      folder.files.filter((f) => f.state).length +
      folder.folders.reduce((n, f) => n + filesModel.changed(f), 0)
    );
  },

  // Letters in order, as editors match: "tmf" finds three-mod-four.md.
  matches(query, path) {
    const q = query.toLowerCase().replace(/\s+/g, "");
    let k = 0;
    for (const c of path.toLowerCase()) if (c === q[k]) k++;
    return k === q.length;
  },

  // Order for a search: the name contains the text (0), the path does (1),
  // only the letters in order (2), no match (-1).
  rank(query, path) {
    const q = query.toLowerCase().trim();
    const lower = path.toLowerCase();
    if (lower.split("/").pop().includes(q)) return 0;
    if (lower.includes(q)) return 1;
    return filesModel.matches(q, path) ? 2 : -1;
  },

  // The files for a search, best first.
  search(query, entries, limit = 300) {
    return entries
      .map((e) => [filesModel.rank(query, e.path), e])
      .filter(([r]) => r >= 0)
      .sort((a, b) => a[0] - b[0] || a[1].path.localeCompare(b[1].path))
      .slice(0, limit)
      .map(([, e]) => e);
  },

  frontMatter(text) {
    const m = /^---\n([\s\S]*?)\n---\n?/.exec(text);
    if (!m) return [{}, text];
    const meta = {};
    for (const line of m[1].split("\n")) {
      const kv = /^([A-Za-z_][\w-]*):\s*(.*)$/.exec(line);
      if (kv && kv[2]) meta[kv[1]] = kv[2].replace(/^"(.*)"$/, "$1");
    }
    return [meta, text.slice(m[0].length)];
  },

  // Top-level declarations of a Lean file, with their lines.
  declarations(text) {
    const found = [];
    const pattern =
      /^(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|noncomputable|partial|unsafe)\s+)*(theorem|lemma|def|abbrev|structure|inductive|class|instance)\s+([^\s:({[]+)/;
    text.split("\n").forEach((line, i) => {
      const m = pattern.exec(line);
      if (m) found.push({ keyword: m[1], name: m[2], line: i + 1 });
    });
    return found;
  },

  // Markdown without HTML comments. MathHarness writes its prompts into new
  // files as comments; the page renders no HTML, so they would show as text.
  // Code blocks and code spans keep theirs.
  withoutComments(src) {
    let out = "",
      fence = null;
    const lines = src.split("\n");
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const mark = line.match(/^\s{0,3}(`{3,}|~{3,})/);
      if (fence) {
        out += line + "\n";
        if (mark && mark[1][0] === fence[0] && mark[1].length >= fence.length)
          fence = null;
        continue;
      }
      if (mark) {
        fence = mark[1];
        out += line + "\n";
        continue;
      }
      // Outside code: drop comments, which may run over several lines.
      let text = line;
      while (i < lines.length) {
        const kept = text.replace(/(`+)[\s\S]*?\1|<!--[\s\S]*?-->/g, (m) =>
          m.startsWith("<!--") ? "" : m,
        );
        const open = kept.replace(/(`+)[\s\S]*?\1/g, "").indexOf("<!--");
        if (open < 0 || i === lines.length - 1) {
          text = kept;
          break;
        }
        text += "\n" + lines[++i];
      }
      out += text + "\n";
    }
    return out.slice(0, -1);
  },

  // Every check of every statement, as MathHarness records them, newest first.
  checks(nodes) {
    const out = [];
    for (const n of nodes)
      for (const c of n.checks || [])
        out.push({ ...c, statement: n.id, title: n.title || n.id });
    return out.sort((a, b) => String(b.at).localeCompare(String(a.at)));
  },

  // Checks for a view: by kind, verdict, statement, seal and text.
  filterChecks(list, by = {}) {
    const q = (by.query || "").toLowerCase().trim();
    return list.filter(
      (c) =>
        (!by.kind || c.kind === by.kind) &&
        (!by.verdict || c.verdict === by.verdict) &&
        (!by.statement || c.statement === by.statement) &&
        (!by.seal || (by.seal === "current") === Boolean(c.current)) &&
        (!q ||
          [c.statement, c.title, c.by, c.file, c.kind, c.verdict]
            .join(" ")
            .toLowerCase()
            .includes(q)),
    );
  },

  // The statement whose blueprint file this is.
  statementOf(nodes, path) {
    return nodes.find((n) => n.file === path) ?? null;
  },

  // Statements that name a Lean declaration, by its last name part.
  statementsFor(nodes, name) {
    const last = name.split(".").pop();
    return nodes.filter((n) =>
      (n.lean || []).some((l) => l === name || l.split(".").pop() === last),
    );
  },
};
if (typeof module !== "undefined") module.exports = filesModel;
