# Files and History

[All pages](README.md) · Before: [The Graph](graph.md) · Next: [The Partner](partner.md)

## Files

The project's own files, to read. Nothing here writes; you edit in your editor.

![The Files area with a statement of the Erdős–Straus example: the tree on the left, the text with its formulas, and its status on the right](images/files.png)

- **The tree** lists what Git tracks and new files it does not ignore. **M** marks a changed file, **U** a new one, a dot a folder with changes below. The field at the top finds a file by name.
- **Read** shows Markdown and LaTeX with their formulas. A link such as `[[solvable]]` opens that statement's file.
- **Source** shows the text with line numbers. Ctrl+F searches in it.
- **Changes** compares the file with the last commit.
- **On the right**: the Git state; for a statement its status and links to the other places; for a Lean file its declarations and the statements that name them.
- **Copy path** copies the full path. **Open in editor** (in the window) opens the editor chosen in [Settings](settings.md#editor).

**All checks**, above the tree, lists every check MathHarness recorded: Lean builds, computations, reviews and signatures, with the verdict, who made it, when, and whether it still matches the present text. Choose one to read its record.

Files over 2 MB and binary files are named, not shown.

## History

What happened in the project, newest first.

![The History of the Erdős–Straus example: journal entries, checks and commits by day](images/history.png)

- **Journal:** notes, questions with their answers, decisions, dead ends.
- **Checks:** Lean builds, computations, reviews and signatures.
- **Reviews and publication:** what you and your co-authors [recorded](shared-records.md).
- **Commits:** the latest 500 that touch the project.
- **Your notes:** your own notes and decisions, when the [Partner](partner.md) is on.

### Commit

A commit keeps the present state of the files in the project's Git history. When files changed since the last one, History shows *Not committed yet* at the top. **Commit…** opens the list:

![The list of changed files, each with a tick and its changes, the name the commit will carry, and a field for a sentence](images/commit.png)

1. Look at the files. **What changed** shows the lines. All are ticked except very large ones and names that look like a key or a password. Untick what should wait.
2. Check the name and the address: everyone who gets the project can read them. If Git does not know them, you enter them here, for this project only.
3. Write one sentence and press **Commit**.

MathHarness checks the record first. If it finds an error, or a file changed while you were reading, nothing is committed and the page says why. If your Git is set to sign, the commit is signed; a key with a passphrase must be unlocked in your system's key agent.

Your own Git hooks do not run. Undoing a commit, branches and sending the project somewhere (`git push`) stay in Git.

### Find something

Filter by kind or statement, or search. Open an entry to read it and to go to its statement or file. The Graph shows where the project stands; History shows how it got there.
