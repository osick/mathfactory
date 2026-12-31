# ADR 0014 — One research graph with derived state

Status: accepted as direction on 15 December 2026, when the owner placed the graph before the discovery laboratory. Decisions 1 to 4 are implemented in `src/mathfactory/graph/` and await owner review. A first cockpit view exists as one lens-driven area beside the existing views (decision 6, first step). Decision 5 is not implemented. Requirements are in `GRAPH_COCKPIT.md`.

## Context

The owner wants every research object connected through one graph, and the state of a problem and its subproblems derived from that graph. A problem counts as certified when it is connected to a Lean certificate and as published when it is connected to a published artifact. A graph cockpit with a good layout is to become the main view and the project's distinguishing feature.

Today the same relations are spread over five places: the MathHarness snapshot, the registry catalog, the review events, the attempt queue and the Partner database. Each view joins them in its own way. [work.py](../../src/mathfactory/work.py), [process.js](../../src/mathfactory/static/process.js) and `project-graph.js` (the Workspace's graph dialog, removed on 17 December 2026 in favour of Show in Graph) each hold a partial projection.

Two existing decisions constrain the design. [ADR 0001](0001-boundaries.md) keeps MathHarness authoritative and allows a future index only as a rebuildable projection, not as a second authority. [AGENTS.md](../../AGENTS.md) forbids deriving a verified status from model output, confidence, a shell exit code or a stale snapshot.

## Decision

1. Build one **research graph** as a read-only projection over the existing stores. It adds no authority. Deleting it loses nothing.
2. Derive state as a set of independent **facets** per node with a pure, deterministic function and one versioned **rule table**. No scalar score. No model call.
3. Make edges **authority-typed**. Each edge type can be minted by exactly one class of source: harness, verifier, external, owner or candidate. Candidate and lineage edges never count toward a facet.
4. For facets that MathHarness owns, the derivation must reproduce MathHarness's result. A disagreement is an error to display, never an override.
5. Add **Problem** and **Publication** records and explicit edge records to the Factory registry, in a new contract version. MathHarness is not changed.
6. Replace the per-view joins with lenses on this one graph, step by step. Existing views keep working until their lens is accepted.

## Consequences

- "State from the graph" stays compatible with the trust boundaries, because an agent cannot create an edge that counts.
- One projection and one rule table replace several ad-hoc joins. The rule table becomes a contract that needs tests and versioning.
- External facets such as reviewed and published need records that only the owner can enter from external evidence. Until then those facets are unknown or missing, and the cockpit must say so.
- A good layout is a real engineering cost. The layout engine is an open decision. A spike on the pilot's capture should compare extending the current layout with vendoring a proven layered layout library.
- The public Atlas can later be an allowlisted export of the same graph.
- Derivation cost grows with graph size. Results can be cached per revision because revisions are immutable.

## Implementation notes, 15 December 2026

- The graph has a contract, `mf/graph/1`, and the rule table has its own version, `mf/graph-rules/1`. Every graph names the rule version it was derived with.
- `build` projects the sources and mints every edge with the authority of its source record. `derive` computes the state. Both are pure. `collect` is the only part that reads a store, and it reads only.
- The MathHarness snapshot does not show whether a machine check is bound to the present sources. A passing record alone is therefore never treated as a certificate. MathHarness's status has to confirm it.
- For a statement with a good status that MathHarness still does not count as solid, although everything it uses is solid, the graph accepts MathHarness's judgement and shows its notes as the reason. The cross-check covers the closure, not this local judgement.
- An edge proposed by an agent keeps its type and gets the authority `candidate`. It is drawn and never counts.

## Layout: own layered layout

A spike on 15 December 2026 compared an own layered layout with two libraries on the three real dependency graphs. Crossings are counted geometrically on the drawn polylines.

| Graph | Statements, dependencies | Own | dagre 3.1.5 (MIT, 52 kB) | ELK 0.12.2 (EPL-2.0, 1.6 MB) |
| --- | --- | --- | --- | --- |
| Erdős–Straus | 13, 23 | 0 | 4 | 0 |
| Five over n | 21, 58 | 55 | 42 | 39 |
| The pilot's capture | 48, 97 | 51 | 132 | 67 |

The own layout takes under 15 ms on each and about 0.3 s for 2000 statements. It is a pure function, deterministic for any input order, and it is unit-tested in Node without a browser. Adding a statement that hangs on an already used one moves no other statement to another layer. It is weaker than both libraries on the long chain of the five-over-n example. In the view that matters less, because dependencies across more than two layers are hidden until asked for.

Decision: keep the own layout in `static/graph-layout.js` for the positions. Reconsider a library layout if larger graphs show clearly worse pictures. Cytoscape can take either without a change to the view.

## Renderer: Cytoscape.js

The first view drew cards as page elements inside a scroll box. The owner objected that a fixed frame does not hold for larger graphs. A second spike on the same day compared that board with Cytoscape.js 3.35.1 (MIT, 443 kB minified, canvas) on the pilot's capture and on synthetic graphs of 500 and 2000 statements, in headless Chromium at 1440 by 900.

| | Page elements in a scroll box | Cytoscape.js in the application |
| --- | --- | --- |
| Whole graph visible at once | No: zoom between 0.7 and 1.6 inside a scroll box | Yes, at any size |
| Wheel zoom, drag to move, pinch | No | Yes |
| First picture, 500 and 2000 statements | 0.3 s and 1.3 s | 0.6 s and 1.9 s |
| A frame while moving, 500 and 2000 | not comparable (the browser scrolls) | 17–22 ms and 22–45 ms |
| Selecting a statement, 500 and 2000 | 0.05 s and 0.16 s | 0.17 s and 0.56 s |
| Elements in the page, 2000 statements | 67 000 | a few canvases |
| Cards as real buttons for assistive technology | Yes | No: carried by the list twin and a spoken line |
| Compound nodes for later subproblems | Would be written by hand | Built in |

Raw speed did not decide this: both keep up in this range, and Cytoscape is slower to select at 2000 statements. The free viewport, the overview at any size and the built-in support for containers decided it. Sigma.js was considered and not measured: it draws points and has no containers. D3 offers building blocks, not a graph view.

Decision: Cytoscape.js draws the picture, vendored unchanged under `static/cytoscape/` with its licence, pinned by checksum in a test. No build step and no network access.

Two consequences:

- The page keeps its strict content security policy. Images from `data:` addresses are blocked, so the lower half of a card (status, facet marks, docked counts) is drawn on a small canvas of our own that follows Cytoscape's viewport. The policy was not loosened.
- A canvas is not readable by assistive technology. The list twin holds the same content, the selection is spoken through a status line, and the keys work on the picture as before.

## Large graphs: folding instead of drawing everything

The owner asked for a picture to walk through at the size of a large formalisation, with thousands of statements. Drawing all of them works (see the measurements above) but nobody can read it. Decision of 15 December 2026: a graph above 150 statements opens folded from its goals, and the reader unfolds what a statement uses. The rule is a pure function in `static/graph-model.js` (`shown`, `opening`, `folded`, `reveal`), tested in Node. The own layout is run again for what is shown, which takes a few milliseconds below a few hundred statements. This is safe for the meaning because the derived state does not depend on the picture: each facet value is closed over all dependencies by the server.

A generated project (`graph/synthetic.py`, `./launch.sh --graph-demo N`) serves as the large example. It is labelled as synthetic in every title and in the page header, is written only to a frozen page, and is never served next to a real project. Measured in headless Chromium with 3051 statements: the page opens in about 1.2 s showing 70 statements, unfolding one statement takes well below a second, and unfolding everything takes about 2.6 s.

## Addition of 29 December 2026: no proposed edges

Decision 3 names five classes of source. Two are gone. The verifier left with the laboratory ([ADR 0029](0029-laboratory-in-its-own-repository.md)). The class `candidate`, an edge proposed by an agent, a model or a heuristic, leaves now: nothing in the program proposed an edge, so the lens "Discovery lineage", which alone drew such edges, could show nothing. A graph is built from MathHarness and the shared records only. The edge types of the lineage family stay in the rule table, without a source; the table's version does not change, because its content does not.

## Not decided here

The named levels are a first proposal in the rule table. The place of Problem records and whether an owner-entered assessment may establish the alignment of a definition stay open.

