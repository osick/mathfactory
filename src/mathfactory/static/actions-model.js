"use strict";
// The Workbench's actions (ADR 0020, steps W5a and W5b): which MathHarness
// command each stage and item offers, which review or publication can be
// recorded, and the fields each form asks for. The server checks every field
// again and builds the command or the record; this only says what to offer.
// Pure, so it is tested in Node.
const actionsModel = (() => {
  // The fields of a form, in order. `need` marks what must be filled.
  const FIELDS = {
    accept_problem: [
      {
        name: "text",
        type: "line",
        label: "Why the question changed (needed if you accepted it before)",
      },
    ],
    answer: [{ name: "text", type: "area", label: "Your answer", need: true }],
    dead_end: [
      { name: "title", type: "line", label: "What was tried", need: true },
      { name: "text", type: "line", label: "What killed it", need: true },
      { name: "reopen_if", type: "line", label: "When to try it again" },
      { name: "about", type: "statement", label: "About (optional)" },
    ],
    decision: [
      { name: "title", type: "line", label: "Your decision", need: true },
      { name: "text", type: "area", label: "Why (optional)" },
      { name: "about", type: "statement", label: "About (optional)" },
    ],
    new_statement: [
      { name: "kind", type: "kind", label: "Kind", need: true },
      {
        name: "ident",
        type: "line",
        label: "Id, as in lemma-bound",
        need: true,
      },
      { name: "title", type: "line", label: "Title", need: true },
      { name: "about", type: "statement", label: "It uses (optional)" },
    ],
    sign: [
      { name: "verdict", type: "verdict", label: "Your verdict", need: true },
      {
        name: "text",
        type: "area",
        label: "A note; for a gap or false, why (needed)",
      },
    ],
    verify: [],
    review_via: [
      {
        name: "judge",
        type: "model",
        label: "The model that reviews",
        need: true,
      },
    ],
    packet: [],
    paper: [],
  };
  // Records of a review or a publication (W5b): written by Math Factory into
  // .mathfactory/records/, not by MathHarness.
  const WITHDRAWN = ["withdrawn", "Withdraw this record"];
  const RESULTS = {
    review: [
      ["correct", "Found it correct"],
      ["problem", "Raised a problem that is still open"],
      ["wrong", "Found it wrong"],
    ],
    posting: [["posted", "Made public"]],
    decision: [
      ["submitted", "Submitted, no decision yet"],
      ["accepted", "Accepted"],
      ["declined", "Declined"],
    ],
  };
  const BY = [
    {
      name: "by",
      type: "line",
      label: "Your handle, as you sign commits (never an e-mail address)",
      need: true,
    },
    { name: "role", type: "line", label: "Your role", need: true, more: true },
  ];
  const STATEMENT = {
    name: "statement",
    type: "statement",
    label: "Statement",
    need: true,
  };
  const RECORDS = {
    review: [
      STATEMENT,
      { name: "result", type: "choice", label: "The reviewer", need: true },
      {
        name: "scope",
        type: "line",
        label: "What was reviewed, as in: the proof, version of 1 December",
        need: true,
      },
      {
        name: "source",
        type: "line",
        label: "Where the report is: a link, or “letter of 1 December”",
      },
      {
        name: "independent",
        type: "select",
        label: "Is the reviewer independent of the authors?",
        choices: [
          ["", "I do not know"],
          ["yes", "Yes"],
          ["no", "No"],
        ],
      },
      {
        name: "reviewer",
        type: "line",
        label: "The reviewer's name (only if they agreed)",
        more: true,
      },
      {
        name: "consent",
        type: "select",
        label: "They agreed to be named to",
        more: true,
        choices: [
          ["", "—"],
          ["group", "everyone with this repository"],
          ["public", "the public"],
        ],
      },
      {
        name: "conflict",
        type: "line",
        label: "A conflict of interest",
        more: true,
      },
      ...BY,
    ],
    posting: [
      STATEMENT,
      { name: "result", type: "choice", label: "What happened", need: true },
      {
        name: "scope",
        type: "line",
        label: "What was made public: title and version",
        need: true,
      },
      {
        name: "source",
        type: "line",
        label: "Its link: arXiv, a public repository, a web page",
      },
      ...BY,
    ],
    decision: [
      STATEMENT,
      { name: "result", type: "choice", label: "What happened", need: true },
      {
        name: "scope",
        type: "line",
        label: "The journal, and the title and version you sent",
        need: true,
      },
      {
        name: "source",
        type: "line",
        label: "Where the decision can be checked: a link, or “letter of …”",
      },
      ...BY,
    ],
  };
  // Which form made a record, and which answer, to fill it in again.
  const MADE = {
    expert_review: ["review", { reported: "correct", disputed: "problem" }],
    dissemination: ["posting", { reported: "posted" }],
    journal: [
      "decision",
      { pending: "submitted", reported: "accepted", failed: "declined" },
    ],
  };
  const KINDS = [
    "lemma",
    "proposition",
    "theorem",
    "corollary",
    "conjecture",
    "definition",
    "computation",
  ];
  const VERDICTS = [
    ["pass", "Correct as written"],
    ["gap", "The proof has a gap"],
    ["false", "The statement is false"],
  ];
  // Commands that change nothing: after them the project is not read again.
  const READS = new Set(["packet"]);

  const offer = (action, label, preset = {}, more = {}) => ({
    action,
    label,
    preset,
    fields: FIELDS[action],
    ...more,
  });

  // A form for a record. An update keeps the statement and who made it.
  const recording = (record, label, preset = {}) => ({
    record,
    label,
    preset: { role: "author", ...preset },
    fields: RECORDS[record]
      .filter((f) => !preset.updates || !["statement", "by"].includes(f.name))
      .map((f) =>
        f.name === "result"
          ? {
              ...f,
              choices: preset.updates
                ? [...RESULTS[record], WITHDRAWN]
                : RESULTS[record],
            }
          : f,
      ),
  });
  function updating(r) {
    const [form, answers] = MADE[r.dimension] ?? [];
    if (!form || r.standing === "past") return [];
    return [
      recording(form, "Update this record", {
        updates: r.id,
        by: r.by,
        role: r.role,
        scope: r.scope,
        source: r.source ?? "",
        result: answers[r.outcome] ?? "",
      }),
    ];
  }

  // PROBLEM.md without headings and hints: empty for the template of a new
  // project, as `asked` in harness.py.
  const asked = (problem) =>
    problem
      .replace(/<!--[\s\S]*?(-->|$)/g, "")
      .replace(/^ {0,3}#{1,6}([ \t].*)?$/gm, "")
      .trim();

  // The actions of a stage, beside its name.
  function forStage(stageId, snapshot) {
    const s = snapshot || {};
    switch (stageId) {
      case "problem":
        return !s.problem_frozen && asked(s.problem || "")
          ? [offer("accept_problem", "Accept the problem")]
          : [];
      case "goal":
        return [offer("new_statement", "New statement")];
      case "experiment":
        return [
          offer("dead_end", "Record a dead end"),
          offer("decision", "Record a decision"),
        ];
      case "results":
      case "certificates":
        return [offer("verify", "Run all machine checks")];
      case "reviews":
        return [
          recording("review", "Record a review", goal(s)),
          offer("packet", "Review packet", goal(s), { fields: [STATEMENT] }),
        ];
      case "publication":
        return [
          recording("posting", "Record a publication", goal(s)),
          recording("decision", "Record a journal decision", goal(s)),
          offer("paper", "Write the paper skeleton"),
        ];
      default:
        return [];
    }
  }

  // A review or a paper is first about the goal.
  const goal = (s) => (s.goals?.length ? { statement: s.goals[0] } : {});

  // The actions on one item in its stage.
  function forItem(stageId, item, node) {
    if (!item) return [];
    if (item.record) return updating(item.record);
    if (item.kind === "question")
      return [offer("answer", "Answer", { question: item.ref })];
    if (!node) return [];
    const on = { statement: item.ref };
    if (node.kind === "computation")
      return [offer("verify", "Run this computation", on)];
    const about = { about: item.ref };
    switch (stageId) {
      case "results":
        return [
          offer("sign", "Sign or reject", on),
          offer("verify", "Check again", on),
          offer("review_via", "Ask an agent to review", on),
          offer("dead_end", "Record a dead end", about),
        ];
      case "certificates":
        return [offer("verify", "Build its Lean proof", on)];
      case "reviews":
        return [
          recording("review", "Record a review", on),
          offer("packet", "Review packet", on),
        ];
      case "publication":
        return [
          recording("posting", "Record a publication", on),
          recording("decision", "Record a journal decision", on),
        ];
      default:
        return [];
    }
  }

  // The request for the server from an offer and what the form holds.
  function request(o, values) {
    const out = o.record ? { form: o.record } : { action: o.action };
    const all = { ...o.preset, ...values };
    for (const [k, v] of Object.entries(all)) {
      if (v == null || v === "") continue;
      if (k === "about") out.statements = [v];
      // The choice of a model is its provider and its name (settings.js).
      else if (k === "judge") [out.provider, out.model] = JSON.parse(v);
      else out[k] = v;
    }
    return out;
  }

  // What is missing before the form can go on, as words; empty when complete.
  function missing(o, values) {
    const all = { ...o.preset, ...values };
    const out = o.fields
      .filter((f) => f.need && !String(all[f.name] ?? "").trim())
      .map((f) => f.label);
    if (
      o.action === "sign" &&
      ["gap", "false"].includes(all.verdict) &&
      !String(all.text ?? "").trim()
    )
      out.push("why");
    if (o.record) {
      const settled = !["submitted", "withdrawn", "", undefined].includes(
        all.result,
      );
      if (settled && !String(all.source ?? "").trim())
        out.push(o.fields.find((f) => f.name === "source").label);
      if (String(all.reviewer ?? "").trim() && !all.consent)
        out.push("to whom the reviewer agreed to be named");
    }
    return out;
  }

  // A record in words, from its exact text: everything a reader will see.
  function summary(r) {
    const independent = { true: "yes", false: "no" }[r.independent];
    return [
      ["What", r.scope],
      ["Source", r.source],
      [
        "Independent of the authors",
        r.dimension === "expert_review" ? independent || "not known" : null,
      ],
      ["Reviewer", r.reviewer],
      [
        "Agreed to be named to",
        { group: "everyone with this repository", public: "the public" }[
          r.consent
        ],
      ],
      ["Conflict of interest", r.conflict],
      ["Recorded by", r.by + ", " + r.role],
    ].filter(([, v]) => v);
  }

  const STATES = {
    running: "Running",
    done: "Done",
    failed: "Failed",
    stopped: "Stopped",
  };

  return {
    FIELDS,
    RECORDS,
    KINDS,
    VERDICTS,
    READS,
    STATES,
    forStage,
    forItem,
    request,
    missing,
    summary,
  };
})();
if (typeof module !== "undefined") module.exports = actionsModel;
