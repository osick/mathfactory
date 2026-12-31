"use strict";
// The Workbench's view model (ADR 0020). Pure functions over the answer of
// GET /api/projects/{id}/workbench: the browser and the Node unit tests load
// the same file. Nothing here decides a state; the server's rule table does.
const benchModel = (() => {
  const STATE_WORDS = { done: "done", now: "in progress", later: "not yet" };

  // The order of the groups in a stage: what needs the mathematician first.
  const GROUP_ORDER = [
    "problem",
    "goal",
    "plan",
    "question",
    "computation",
    "conversation",
    "check again",
    "open",
    "rests on something open",
    "partly",
    "proved",
    "Lean, not compared with the words",
    "no Lean yet",
    "checked by Lean",
    "record waiting",
    "recorded",
    "record",
    "record past",
  ];
  const GROUP_LABELS = {
    problem: "The problem",
    goal: "Goal",
    plan: "Its plan",
    question: "Open questions",
    computation: "Computations",
    conversation: "Conversations with the Partner",
    "check again": "Check again",
    open: "Open",
    "rests on something open": "Proved, but rests on something open",
    partly: "Partly proved",
    proved: "Proved",
    "Lean, not compared with the words":
      "Lean, not yet compared with the words",
    "no Lean yet": "No Lean yet",
    "checked by Lean": "Checked by Lean",
    "record waiting": "Not counting yet",
    recorded: "Statements",
    record: "Records",
    "record past": "Replaced, or for an earlier text",
  };
  const groupLabel = (g) =>
    GROUP_LABELS[g] ?? (g ? g[0].toUpperCase() + g.slice(1) : "Other");

  // Items keep the server's order (on the plan first, nearest the goal first);
  // groups follow GROUP_ORDER, unknown ones last in order of appearance.
  function groups(items) {
    const byGroup = new Map();
    for (const item of items) {
      if (!byGroup.has(item.group)) byGroup.set(item.group, []);
      byGroup.get(item.group).push(item);
    }
    const rank = (g) => {
      const i = GROUP_ORDER.indexOf(g);
      return i < 0 ? GROUP_ORDER.length : i;
    };
    return [...byGroup]
      .map(([group, list], i) => ({ group, label: groupLabel(group), list, i }))
      .sort((a, b) => rank(a.group) - rank(b.group) || a.i - b.i)
      .map(({ group, label, list }) => ({ group, label, items: list }));
  }

  const BROKEN = ["failed", "stale", "disputed"];
  const value = (path, facet) => path?.find((s) => s.facet === facet)?.value;
  // How a row is marked: from its path, never from a guess.
  function tone(item) {
    const path = item.path;
    if (!path) return "none";
    // A journal that declines, or a posting of an earlier text, says nothing
    // about the mathematics.
    if (path.some((s) => s.facet !== "published" && BROKEN.includes(s.value)))
      return "broken";
    const proved = value(path, "proved");
    const lean = value(path, "certified");
    if (
      proved === "established" &&
      ["established", "not_applicable"].includes(lean)
    )
      return "good";
    const own = path.find((s) => s.facet === "proved")?.own;
    if (
      proved === "established" ||
      own === "established" ||
      proved === "partial"
    )
      return "part";
    if (proved === "not_applicable" && lean === "established") return "good";
    return "open";
  }
  const TONE_WORDS = {
    good: "proved",
    part: "partly",
    open: "open",
    broken: "check again",
    none: "",
  };

  // The word beside a row: a definition with a Lean proof is "in Lean", it
  // has nothing to prove.
  function toneWord(item) {
    const t = tone(item);
    if (t === "good" && value(item.path, "proved") === "not_applicable")
      return "in Lean";
    return TONE_WORDS[t];
  }

  // One step of a statement's path: its mark and how it reads.
  function step(s) {
    if (s.value === "established") return { mark: "✓", cls: "yes" };
    if (s.value === "not_applicable") return { mark: "–", cls: "na" };
    if (BROKEN.includes(s.value)) return { mark: "!", cls: "broken" };
    if (s.value === "partial" || s.own === "established")
      return { mark: "◐", cls: "part" };
    return { mark: "", cls: "no" };
  }

  // The facet a stage is about: its reason is shown first in the detail.
  const STAGE_FACET = {
    goal: "proved",
    experiment: "proved",
    results: "proved",
    certificates: "certified",
    reviews: "reviewed",
    publication: "published",
  };
  function why(stageId, item) {
    if (!item.path) return "";
    const facet = STAGE_FACET[stageId];
    if (stageId === "certificates" && item.group?.startsWith("Lean, not"))
      return item.path.find((s) => s.facet === "aligned")?.reason ?? "";
    return item.path.find((s) => s.facet === facet)?.reason ?? "";
  }

  // What a stage opens on: the item of its "Next here", else its first item.
  function firstItem(stage) {
    const refs = stage.items.map((i) => i.ref);
    if (stage.next && refs.includes(stage.next.ref)) return stage.next.ref;
    return refs[0] ?? null;
  }

  // The part of the address after the area: "results" or "results/<ref>".
  function format(stageId, ref) {
    return ref ? stageId + "/" + ref : stageId || "";
  }
  function parse(text, stages) {
    const ids = stages.map((s) => s.id);
    const slash = (text || "").indexOf("/");
    const stageId = slash < 0 ? text : text.slice(0, slash);
    if (!ids.includes(stageId)) return null;
    const ref = slash < 0 ? null : text.slice(slash + 1);
    const stage = stages.find((s) => s.id === stageId);
    return {
      stage: stageId,
      item: ref && stage.items.some((i) => i.ref === ref) ? ref : null,
    };
  }

  // The stage the page opens on: the first in progress, else the last done,
  // else the first. Where the work stands, not a recommendation.
  function opening(stages) {
    const now = stages.find((s) => s.state === "now");
    if (now) return now.id;
    const done = stages.filter((s) => s.state === "done");
    return (done.at(-1) ?? stages[0])?.id ?? null;
  }

  // The statements that use a statement, from the snapshot's own edges.
  function usedBy(nodes, ref) {
    const out = [];
    for (const n of nodes) if ((n.uses || []).includes(ref)) out.push(n.id);
    return out;
  }

  // Partner conversations as Experiment items: one per thread, its first
  // question as the title, newest first.
  function conversations(turns) {
    const threads = new Map();
    for (const t of turns || []) {
      if (!threads.has(t.thread))
        threads.set(t.thread, {
          ref: "thread:" + t.thread,
          kind: "conversation",
          title: t.question,
          group: "conversation",
          on_plan: false,
          distance: null,
          path: null,
          note: "",
          about: t.ref || null,
          created: t.created || "",
          turns: 0,
          last: "",
        });
      const item = threads.get(t.thread);
      item.turns += 1;
      if ((t.created || "") > item.last) item.last = t.created;
    }
    return [...threads.values()].sort((a, b) =>
      (b.last || "").localeCompare(a.last || ""),
    );
  }

  // The Graph filtered by a stage (ADR 0020, step W3): each statement of the
  // stage gets the graph's own value for its group, so the cockpit fills it
  // as it fills a facet. What is not in the stage is not_applicable: dimmed.
  const GROUP_VALUE = {
    proved: "established",
    "checked by Lean": "established",
    recorded: "established",
    "rests on something open": "partial",
    partly: "partial",
    "Lean, not compared with the words": "partial",
    open: "missing",
    "no Lean yet": "missing",
    "check again": "failed",
  };
  const TONE_VALUE = {
    good: "established",
    part: "partial",
    open: "missing",
    broken: "failed",
  };
  function stageValue(item) {
    return GROUP_VALUE[item.group] ?? TONE_VALUE[tone(item)] ?? null;
  }
  // Only statements are cards in the graph; questions are not.
  function stageValues(stage) {
    const values = new Map();
    for (const item of stage?.items ?? []) {
      const value = item.path ? stageValue(item) : null;
      if (value) values.set("claim:" + item.ref, value);
    }
    return values;
  }
  // The legend of a stage: each group with its count and the fill it gets.
  function legend(stage) {
    return groups(stage?.items ?? []).map((g) => ({
      group: g.group,
      label: g.label,
      count: g.items.length,
      value: g.items[0].path ? stageValue(g.items[0]) : null,
    }));
  }
  // Where a statement opens in the Workbench: in the stage asked for if it is
  // there, else in the first stage, in this order, that lists it.
  const HOMES = [
    "results",
    "certificates",
    "goal",
    "experiment",
    "reviews",
    "publication",
  ];
  function stageOf(stages, ref, preferred) {
    const has = (id) =>
      stages.find((s) => s.id === id)?.items.some((i) => i.ref === ref);
    if (preferred && has(preferred)) return preferred;
    return HOMES.find(has) ?? null;
  }

  return {
    STATE_WORDS,
    stageValue,
    stageValues,
    legend,
    stageOf,
    TONE_WORDS,
    toneWord,
    groups,
    groupLabel,
    tone,
    step,
    why,
    firstItem,
    format,
    parse,
    opening,
    usedBy,
    conversations,
  };
})();
if (typeof module !== "undefined") module.exports = benchModel;
