"use strict";

// Parse math before Markdown emphasis and escapes. Preserve code spans verbatim.
const markdown = window.markdownit({ html: false, linkify: false });
// Comments are prompts for the author, not content (see files-model.js).
markdown.core.ruler.before("normalize", "without_comments", (state) => {
  // A page that loads this file without files-model.js draws the text as it is.
  if (typeof filesModel !== "undefined")
    state.src = filesModel.withoutComments(state.src);
});
markdown.inline.ruler.before(
  "escape",
  "math_and_references",
  (state, silent) => {
    const start = state.pos;
    const src = state.src;
    const pair = [
      ["$$", "$$"],
      ["$", "$"],
      ["\\(", "\\)"],
      ["\\[", "\\]"],
      ["[[", "]]"],
    ].find(([open]) => src.startsWith(open, start));
    if (!pair) return false;
    const [open, close] = pair;
    const first = start + open.length;
    let end = src.indexOf(close, first);
    while (end >= 0 && src[end - 1] === "\\")
      end = src.indexOf(close, end + close.length);
    if (end <= first || end + close.length > state.posMax) return false;
    const value = src.slice(first, end);
    if (open === "[[" && /[\n\]]/.test(value)) return false;
    if (!silent) {
      const token = state.push(open === "[[" ? "statement_ref" : "math", "", 0);
      token.content = value;
      token.markup = open;
    }
    state.pos = end + close.length;
    return true;
  },
);
const escaped = markdown.utils.escapeHtml;
markdown.renderer.rules.statement_ref = (tokens, i) =>
  '<span class="statement-ref">' + escaped(tokens[i].content) + "</span>";
markdown.renderer.rules.math = (tokens, i) => {
  const token = tokens[i];
  const display = token.markup === "$$" || token.markup === "\\[";
  return (
    '<span class="' +
    (display ? "formula display" : "formula") +
    '">' +
    escaped(token.content) +
    "</span>"
  );
};
// Never load remote resources or allow source HTML, file links, or executable URLs.
markdown.renderer.rules.image = (tokens, i) => escaped(tokens[i].content);
markdown.validateLink = (url) => /^https?:\/\//i.test(url);
function prose(text) {
  const p = element("div", null, "prose");
  p.innerHTML = markdown.render(text);
  for (const a of p.querySelectorAll("a")) {
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  }
  for (const ref of p.querySelectorAll(".statement-ref")) {
    const id = ref.textContent;
    if (!nodes.has(id)) {
      ref.replaceWith(link(id));
      continue;
    }
    const a = element("a", id);
    a.href = "#reader";
    a.onclick = (e) => {
      e.preventDefault();
      select(id);
    };
    ref.replaceWith(a);
  }
  for (const f of p.querySelectorAll(".formula")) {
    const source = f.textContent;
    try {
      katex.render(source, f, {
        displayMode: f.classList.contains("display"),
        trust: false,
        throwOnError: false,
        maxExpand: 500,
        maxSize: 10,
      });
    } catch {
      f.textContent = source;
    }
  }
  return p;
}
