# The Workbench

[All pages](README.md) · Before: [Your first project](first-project.md) · Next: [The Graph](graph.md)

A project opens in the Workbench. It shows where the work stands between the problem and its publication, and what you can do next.

![The Workbench: the bar of seven stages, the items of one stage on the left, one statement in detail on the right](images/workbench.png)

Looking around changes nothing. Something is written only when you press **Run** or **Write the record** in a dialog that has shown you what it does.

## The seven stages

The bar shows **Problem, Goal, Experiment, Results, Certificates, Reviews, Publication**. Each is *done*, *in progress* or *not yet*, with a count such as *8 of 10 proved*. The page opens on the first stage in progress. Click a stage, or move along the bar with the arrow keys.

| Stage | Holds |
| --- | --- |
| Problem | the question and what counts as an answer, in `PROBLEM.md` |
| Goal | the statement to reach, named in `mh.toml`, and its plan: the statements it uses |
| Experiment | computations, open questions in the journal and conversations with the Partner: evidence and ideas, never a proof |
| Results | each statement, whether it is proved, and on what it rests |
| Certificates | which statements a Lean proof checked, and whether each Lean definition was compared with the words |
| Reviews | reviews by people, with their source |
| Publication | where the result was made public, or a journal's decision |

A stage has at most one **Next here**: MathHarness's own suggestion under Results, for example, or an open question under Experiment. **How is this decided?** names the rule and its source. Nothing is ranked or scored, and no model estimates anything. The status of a statement is MathHarness's.

## One statement

Click a statement on the left. On the right you see its text and its path: **Stated, Proved, Lean, Matches words, Reviewed, Published**. A half circle on *Proved* means that its own proof is not checked yet, or that it rests on something open. The line below names what.

In the list, a full dot is a statement that is proved and checked by Lean, a half dot one that is proved without Lean or only partly, and an empty dot an open one.

From there:

- **Read in full** shows the statement with its proof, the recorded evidence and the journal entries that name it. Links in the text lead to the statements it uses; **←** goes back.
- **Show in Graph** and **Open in Files** show it in the other places. In the window, **Open in editor** opens its file.
- **Ask the Partner about this** starts a conversation beside the page, when the [Partner](partner.md) is on. So does **Keep a note on this**, for your own notes.
- **Computer runs on this statement**, where there are any, are said in one sentence each, with what they show and what they do not. **How this was produced** holds the program, the commit and the command to repeat the run.

## What you can do in each stage

| Stage | You can |
| --- | --- |
| Problem | **Accept the problem** as `PROBLEM.md` states it. After that a change needs a reason. |
| Goal | start a **New statement** from a template. You write it in the file. **Bring in earlier work**: statements from a LaTeX text, or a file kept as a source ([how](first-project.md#bring-in-earlier-work)). |
| Experiment | **Answer** an open question, **Record a dead end** or **Record a decision**, **Run this computation**. |
| Results | **Sign or reject** a statement: correct as written, the proof has a gap, or the statement is false. **Check again** or **Run all machine checks**. **Ask an agent to review** it. |
| Certificates | **Build its Lean proof**, or run all machine checks. |
| Reviews | **Record a review** you received from a person. **Review packet** collects what a reviewer needs to read, for you to send. |
| Publication | **Record a publication** or a **journal decision**. **Write the paper skeleton**: `paper/main.tex`, to edit into the paper. |

Every action shows a sentence, the exact MathHarness command and what it writes. Then you press **Run**, or you don't.

- **Machine checks** run the project's own Lean files and programs on your computer. They can take minutes; you can close the dialog meanwhile, and **Stop** ends them. Run them only in a project you [trust](privacy.md#projects-from-other-people).
- **An agent's review** asks a model you choose each time, better not the one that wrote the proof. It may cost money, and the page asks for your consent to that separately. The agent works in a copy of the project without the journal and the notes, so it does not learn who wrote the proof or how. It can read the other files there and compute with Python; what it reads goes to its provider. The cost it reports is listed in `journal/runs.jsonl`.
- **A review, a publication or a journal decision** is recorded by Math Factory itself and counts after you commit it signed. See [Reviews, publications and co-authors](shared-records.md).

When an action ends, the project is read again and the entry is in [History](files-and-history.md#history). Nothing is committed; that stays yours.

## After a change outside

**↻** at the bottom of the menu reads the project again, after you edited a file or an agent worked in it.

The address names the stage and the item, so Back and Forward work.
