# Words used in Math Factory

[All pages](README.md)

Math Factory uses MathHarness's words and adds a few of its own. Where MathHarness defines a word, its definition holds; this page repeats it.

## From MathHarness

**Project.** A folder that MathHarness keeps, usually a Git repository. It holds `PROBLEM.md`, the blueprint, the journal, the checks and the Lean sources.

**Problem.** The question, in `PROBLEM.md`, in the mathematician's words: what is asked, what would count as an answer, what is known. `mh problem accept` freezes it.

**Blueprint.** The statements of the project, one Markdown file each in `blueprint/`, and how they use one another.

**Statement.** One mathematical claim, lemma or definition in the blueprint. It has an id (`three-mod-four`), a title and a text, and it can name the statements it uses, a Lean declaration or a computation.

**Goal.** A statement that answers the problem, usually `blueprint/main.md`.

**Route.** The statements a goal rests on. *Route 6/11 solid* in the status bar means: 6 of the 11 statements on the route are solid.

**Status.** How far a statement is checked. MathHarness computes it from the record; nobody writes it down.

| Status | Meaning |
| --- | --- |
| open | stated, no proof yet. A conjecture is always open. |
| claimed | a proof is written; nobody else has checked it |
| gap | a check of the present text found a hole, or its Lean build or computation fails |
| reviewed | an independent review of the present text passed |
| verified | reviewed, and machine-checked: a Lean proof whose statement the reviewer compared, or a computation that re-runs |
| refuted | shown to be false |
| cited | taken from the literature, with its source |
| definition | a definition |

**Solid.** Reviewed, verified, cited or a definition, and everything it uses is solid. A statement that names a Lean proof or a computation is solid only when that check passed for the present text and sources.

**Check.** A record that something was checked: a Lean build, a computation run, or a review. It has a kind (`lean`, `run`, `review`), a verdict (`pass`, `fail`), who made it and when. It is kept as a file in `checks/`.

**Seal.** A fingerprint of a statement's present text and sources. A check counts for the seal it was made on. **Old seal:** the statement or what it uses has changed since the check, so the check no longer counts, though it stays in the record.

**Journal.** Dated entries in `journal/`: notes, decisions, dead ends, and questions for the mathematician with their answers.

**Suggestion.** What `mh next` proposes as worth doing now, with its reason. Math Factory shows the first one under Results as *Next here*. It never runs them on its own.

## From Math Factory

**Workbench.** Where a project opens: seven stages from the problem to publication, each done, in progress or not yet, with at most one *Next here*. A statement's **path** is how far it got: Stated, Proved, Lean, Matches words, Reviewed, Published. The Workbench arranges what MathHarness records; it decides no status.

**Read in full.** A statement in full, opened from its item in the Workbench: the text with its mathematics, and beside it the Evidence, Journal, Project and Your notes tabs.

**Graph.** The research graph: the statements and their evidence, and what is established for the problem. It is derived from the records each time; nothing is stored twice.

**Facet.** One kind of evidence for a statement in the Graph, such as *Stated*, *Proved*, *Certified* (Lean), *Computed*, *Reviewed* or *Published*. Each facet is shown on its own: established, partial, missing, stale, disputed, failed, unknown or not applicable. There is no overall score.

**Level.** A named set of facets on the Graph's ladder: *solved* (stated and proved), *certified* (and certified), *reviewed*, *published*. A problem can be certified and not reviewed.

**History.** The project's timeline: journal entries, checks, commits and your own notes and decisions.

**Your notes and decisions.** What you wrote or decided on a statement, shown beside it in the Workbench.

**Computer run.** A program the computer ran on a statement, such as a search for solutions up to a bound. The Workbench says in one sentence what came out; **How this was produced** holds the record of the run (program, commit, hashes, the command for the full output). A run is evidence, never a proof.

**Partner.** The Research Partner: a conversation about the project with a model you choose. Its answers are drafts. They are never evidence and never change a status. It can also [work](partner.md#let-it-work) in a copy of the project.

**Proposal.** What the Partner wrote in its copy, shown for you to keep or discard. **Keep** makes it one commit in your project; it is not a signature.

**Record.** Anything written down with its date and author: a check, a journal entry, a note, a review, a publication. MathHarness writes the checks and the journal, also when you press Run in Math Factory. Math Factory writes your own notes, and the records of reviews and publications.

**Private link.** The address `mathfactory open --browser` prints, with a secret part. Only a page opened from it gets the project's data.
