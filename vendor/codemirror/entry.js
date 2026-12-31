// Everything the page takes from CodeMirror 6, as the global CM. The viewer
// uses it read-only; the commands and history are here for a later editor.
export { EditorState, Compartment, StateEffect, StateField } from "@codemirror/state";
export {
  EditorView,
  keymap,
  lineNumbers,
  highlightActiveLine,
  highlightActiveLineGutter,
  highlightSpecialChars,
  drawSelection,
  Decoration,
} from "@codemirror/view";
export {
  StreamLanguage,
  syntaxHighlighting,
  HighlightStyle,
  defaultHighlightStyle,
  foldGutter,
  foldKeymap,
  bracketMatching,
  LanguageSupport,
} from "@codemirror/language";
export { tags } from "@lezer/highlight";
export { search, searchKeymap, highlightSelectionMatches, openSearchPanel } from "@codemirror/search";
export { defaultKeymap, history, historyKeymap, indentWithTab } from "@codemirror/commands";
// Only the Markdown language: markdown() would bring HTML, CSS and JavaScript.
export { markdownLanguage } from "@codemirror/lang-markdown";
export { python } from "@codemirror/lang-python";
export { json } from "@codemirror/lang-json";
export { unifiedMergeView, MergeView } from "@codemirror/merge";
import { toml } from "@codemirror/legacy-modes/mode/toml";
import { stex } from "@codemirror/legacy-modes/mode/stex";
import { shell } from "@codemirror/legacy-modes/mode/shell";
import { yaml } from "@codemirror/legacy-modes/mode/yaml";
export const modes = { toml, stex, shell, yaml };
