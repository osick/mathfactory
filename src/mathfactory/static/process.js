"use strict";

// The steps of a note on a statement: the question, the conversation it came
// from, and the recorded checks.
function researchProcess(item, data, tab, remember) {
  const ref = item.ref;
  const threads = data.conversations?.[ref] || [];
  const turn = item.turn
    ? threads.find((t) => t.id === item.turn)
    : threads.at(-1);
  const section = element("section", null, "process");
  section.setAttribute("aria-label", "Research process");
  const heading = element("div", null, "process-head");
  heading.append(
    element("strong", "Research process"),
    element("small", "You · Research Director"),
  );
  section.append(heading);
  function stage(name, description, state, label, callback) {
    const row = element("div", null, "stage");
    row.dataset.state = state;
    const mark = element(
      "span",
      state === "recorded" ? "✓" : state === "next" ? "→" : "·",
      "stage-mark",
    );
    mark.setAttribute("aria-label", state);
    row.append(mark, element("strong", name), element("span", description));
    if (callback) row.append(button(label, callback, "link"));
    section.append(row);
    return row;
  }
  const talk = () => window.partnerUI.discuss(ref);
  stage(
    "Research question",
    ref + " · " + nodes.get(ref).status_text,
    "recorded",
    "Statement",
    () => window.workUI.openSelected(),
  );
  stage(
    "Conversation",
    turn ? turn.question : "Ask Partner about this result.",
    turn ? "recorded" : "next",
    turn ? "Resume" : "Discuss",
    turn
      ? () => {
          remember();
          window.partnerUI.origin(turn.id);
        }
      : talk,
  );
  stage(
    "Claim evidence",
    nodes.get(ref).checks.length + " recorded checks",
    "recorded",
    "Inspect",
    () => tab("Evidence"),
  );
  return section;
}
