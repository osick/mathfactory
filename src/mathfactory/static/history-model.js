"use strict";
// History: the project's timeline. What happened and when, newest first, from
// records that exist already: MathHarness's journal and checks, the shared
// records of reviews and publications, the
// repository's commits, and the researcher's own decisions in Work. Pure, so
// it is tested in Node.
const historyModel = {
  KINDS: {
    journal: "Journal",
    check: "Checks",
    record: "Reviews and publication",
    commit: "Commits",
    mine: "Your notes",
  },

  // Words for the actions recorded in Work.
  ACTIONS: {
    save: "Note saved",
    resolve: "Resolved",
    set_aside: "Set aside",
    reopen: "Reopened",
    track: "Note started",
    accept: "Accepted",
    reject: "Rejected",
    investigate: "Follow-up opened",
  },

  // nodes: [{id, title, file, checks}], journal: MathHarness entries,
  // commits: [{hash, at, author, subject, files}], work: Work items with events.
  // records: the shared records, with their plain words.
  timeline({
    nodes = [],
    journal = [],
    commits = [],
    work = [],
    records = [],
  }) {
    const out = [];
    const titles = new Map(nodes.map((n) => [n.id, n.title || n.id]));
    const byFile = new Map(
      nodes.filter((n) => n.file).map((n) => [n.file, n.id]),
    );
    for (const j of journal) {
      const refs = (j.nodes || []).filter((id) => titles.has(id));
      out.push({
        kind: "journal",
        at: j.at,
        label: j.kind || "note",
        title: j.title || j.id,
        text: [j.body, j.why, j.reopen_if].filter(Boolean).join("\n\n"),
        statements: refs,
        open: Boolean(j.open),
      });
      if (j.answer && j.answered_at)
        out.push({
          kind: "journal",
          at: j.answered_at,
          label: "answer",
          title: j.title || j.id,
          text: j.answer,
          by: j.answered_by || "",
          statements: refs,
        });
    }
    for (const n of nodes)
      for (const c of n.checks || [])
        out.push({
          kind: "check",
          at: c.at,
          label: c.kind,
          verdict: c.verdict,
          title: titles.get(n.id),
          by: c.by || "",
          current: Boolean(c.current),
          statements: [n.id],
          file: c.file || "",
        });
    for (const r of records)
      out.push({
        kind: "record",
        at: r.at,
        label: r.words,
        title: r.statements.map((id) => titles.get(id) || id).join(", "),
        text: [r.scope, r.source, r.why].filter(Boolean).join("\n\n"),
        by: r.by,
        statements: r.statements.filter((id) => titles.has(id)),
        files: [r.file],
      });
    for (const c of commits) {
      const refs = [
        ...new Set(c.files.map((f) => byFile.get(f)).filter(Boolean)),
      ];
      out.push({
        kind: "commit",
        at: c.at,
        label: c.hash.slice(0, 8),
        title: c.subject,
        by: c.author,
        files: c.files,
        statements: refs,
      });
    }
    for (const item of work)
      for (const e of item.events || [])
        out.push({
          kind: "mine",
          at: e.at,
          label: historyModel.ACTIONS[e.action] || e.action,
          title: item.title,
          text: e.note || "",
          statements: titles.has(item.ref) ? [item.ref] : [],
          item: item.id,
        });
    // Newest first; the same moment keeps the order above.
    return out
      .filter((e) => e.at && !isNaN(Date.parse(e.at)))
      .map((e, i) => [e, i])
      .sort((a, b) => Date.parse(b[0].at) - Date.parse(a[0].at) || a[1] - b[1])
      .map(([e]) => e);
  },

  filter(entries, by = {}) {
    const q = (by.query || "").toLowerCase().trim();
    return entries.filter(
      (e) =>
        (!by.kind || e.kind === by.kind) &&
        (!by.statement || e.statements.includes(by.statement)) &&
        (!q ||
          [e.title, e.text, e.by, e.label, ...(e.files || [])]
            .join(" ")
            .toLowerCase()
            .includes(q)),
    );
  },

  // [[day, entries]] in the order given; the day in the reader's time zone.
  days(entries) {
    const groups = new Map();
    for (const e of entries) {
      const d = new Date(e.at);
      const day = [
        d.getFullYear(),
        String(d.getMonth() + 1).padStart(2, "0"),
        String(d.getDate()).padStart(2, "0"),
      ].join("-");
      if (!groups.has(day)) groups.set(day, []);
      groups.get(day).push(e);
    }
    return [...groups];
  },
};
if (typeof module !== "undefined") module.exports = historyModel;
