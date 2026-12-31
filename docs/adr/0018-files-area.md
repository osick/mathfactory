# ADR 0018 — A Files area: a viewer now, an editor possible later

Status: accepted by the owner on 16 December 2026, who asked for "a viewer, but keep the possibilities for an editor later". The viewer is implemented. The editor is not decided.

## Context

The project is a Git repository, and work on it is work on its files: the blueprint, Lean, code, notes, the journal. Until now Math Factory showed the project only through MathHarness: statements, checks, the graph. To see a file, the author left for a file manager or an editor. In the desktop window ([ADR 0015](0015-production-model.md), step 2) that break is more noticeable than in a browser tab.

The owner tried a click dummy (now `docs/prototypes/files/`) with a file tree, a viewer, an editor and a File menu, and chose the viewer first.

Lean is the special case. Editing Lean is only useful with its language server and infoview, which the Lean extension of VS Code provides. Math Factory does not try to replace that.

## Decision

**A Files area** beside Workspace and Graph. It has three panes:

- **the tree** of the project's files, with a name search;
- **the file:**
  - **Read**: Markdown rendered with its formulas and statement links;
  - **Source**: line numbers, highlighting and search in the file;
  - **Changes**: the file against its last commit;
- **facts:**
  - Git state, size and lines;
  - the statement of a blueprint file, with its status from MathHarness;
  - the declarations of a Lean file, linked to the statements that name them;
  - "Copy path", and in the window "Open in editor".

The address names the file (`#/project/files/blueprint%2Fmain.md`), so Back, Forward, reload and bookmarks work.

**Read-only.** Nothing in this decision writes to a project.

**Which files.**

- **In a Git repository:** what Git tracks, plus new files it does not ignore. Build output, `.lake`, caches and ignored secrets stay out.
- **Without Git:** the folder without hidden entries (except `.mathfactory/`) and without the usual build folders.
- **Never:** anything inside `.git`, and no link that leads out of the folder. A file is served only if it is in that list. Files over 2 MB and binary files are named but not shown.
- **Git runs safely:** as elsewhere, it runs without the project's hooks and file system monitor.

**Where.**

- **Available:** `mathfactory open` (with and without the Partner), the development server and the pinned examples.
- **Not available:** a registry capture, which is a record and not a folder, and frozen views, which hold snapshots only.

**CodeMirror 6** shows source and changes. It is read-only now, so that an editor, if one comes, is the same view made writable.

- **Bundle:** CodeMirror publishes ES modules only. `vendor/codemirror/` builds one script from exact versions. The build is reproducible, and a test checks its hash and the licences of all 22 packages, all MIT.
- **Size:** 484 KB, of which the Markdown, Python and JSON grammars and the diff view are part. The HTML, CSS and JavaScript grammars that `markdown()` pulls in are left out.
- **Lean:** has no CodeMirror grammar, so a small stream grammar in `files.js` colours comments, strings, keywords and numbers.
- **Not chosen:**
  - **Prism or highlight.js:** smaller, but they only colour text and would be replaced by an editor.
  - **Monaco:** several megabytes, with web workers that the content security policy does not allow.
  - **Theia or code-server:** a second VS Code inside the window.

**In the window, "Open in editor".** The page names a project and a file. The window asks the server for that project's list and acts only on a file in it:

- With VS Code installed (`code`), it starts `code -g <file>` without a shell.
- Otherwise it shows the file in its folder.

The page gains no other capability. The View menu switches between Workspace, Files and Graph (Ctrl+1 to 3).

## If an editor comes later

It needs its own decision. It is the first time Math Factory would write into a repository. From the analysis and the click dummy, it would need at least these:

- **Never overwrite silently:** saving checks that the file is unchanged since it was opened. If an agent or another program changed it, both changes are shown and the author chooses.
- **No commits:** a save writes the file, and Git shows the change.
- **Not for agents:** agents never write through the editor.
- **Statements:** editing a statement warns that MathHarness will count its checks as stale.
- **Read-only parts:** `checks/` and `journal/` stay read-only, because MathHarness writes them. Lean and code stay in the author's editor.

## Consequences

- **Exposure:** the local API now serves the contents of project files, behind the same private link as everything else. A file that is neither committed nor ignored, such as a `.env` missing from `.gitignore`, is listed like any new file.
- **More to maintain:** one more vendored library with its own build recipe. When CodeMirror is updated, `vendor/codemirror/README.md` says what to change.
- **Lean views:** these are for reading, without the information the Lean language server gives. For that, the author opens the file in VS Code.
