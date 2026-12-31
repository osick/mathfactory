# The Graph

[All pages](README.md) · Before: [The Workbench](first-steps.md) · Next: [Files and History](files-and-history.md)

The Graph shows all statements of the project and how they rest on each other. Read it from right to left: what a statement uses stands to its left, the goal at the right.

![The Graph of the Erdős–Straus example, with the statement chosen in the middle and its evidence at the right](images/graph.png)

## What is established

At the top stands the ladder: **solved, certified, reviewed, published**. Each step says what it still needs. Below it, *Proved · missing · 8 of 10 on the route* means: the problem as a whole is not proved, and 8 of the 10 statements on its route that need a proof are.

Each card has one mark per kind of evidence. Choose a card to read them in words, each with the record behind it or the statements that block it. A kind of evidence is *established, partial, missing, stale* (the text changed since), *disputed, failed, unknown* or *not applicable*. There is no overall score.

A solid line is a proof dependency. A dashed one is evidence, a source or a question, never a proof.

## See one stage

Above the graph there is one filter for each stage of the Workbench, and **Everything**. A stage colours the statements by their group there and dims the rest. Under Certificates, for example: checked by Lean (filled), Lean not yet compared with the words (half), no Lean yet (dashed). **Open in the Workbench** takes a statement back to that stage.

With **Everything**, **Lens** chooses what fills the cards: one kind of evidence, what blocks a step of the ladder, or MathHarness's status.

## Move around

- The wheel zooms, dragging moves, **Fit** shows everything. A click beside the cards returns to the problem.
- A graph with more than 150 statements opens folded around its goals. The round handle on a card, a double click or Enter unfolds what it uses. **Unfold all** and **Off route** show the rest.
- **Far links** also draws the connections across several layers.
- The search field marks matches; Enter walks through them. Arrow keys follow dependencies; J and K walk in reading order.
- **List** shows the same as a table.
