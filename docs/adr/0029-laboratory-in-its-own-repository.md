# ADR 0029 — The laboratory lives in a repository of its own

Status: **accepted** on 29 December 2026 by the owner ("one product"). Built on the same day: the laboratory stands in its own private repository, and Math Factory no longer contains it.

## Context

Math Factory grew out of trials. Two of them stayed in the code although no user could reach them: they were started by three scripts in the checkout (`launch.sh`, `agents.sh`, `registry.sh`), never by `mathfactory open`, `mathfactory doctor` or the window.

1. **Local workers and delegation.** A queue, a sandboxed worker, a verifier and a small local model, for one equation on two pinned examples ([ADR 0006](0006-local-attempts.md) to [0011](0011-live-work.md)).
2. **The registry.** A capture of a project at one commit, a workspace on a capture, a review desk with notes on venues, a dossier and a frozen page ([ADR 0003](0003-local-registry.md) to [0005](0005-private-workspace.md), [0012](0012-private-process.md)).

The product carried their code, their buttons (hidden by a mark on the page), their routes and their kinds of records in the graph. A product that ships code for one sample is not one product.

## Decision

1. **The laboratory is a private repository of its own.** It starts as the whole tree of Math Factory on the evening of 28 December 2026, unchanged, in one first commit. Nothing in it was edited: the three scripts and the three files that recorded jobs name by their hash are as they were. It has its own environment and runs nothing on a hosting service.
2. **Math Factory deletes it.** Gone are the modules `agents/` and `registry/`, the frozen page, the two helper modules of the Partner for delegation and for audits of a capture, the three scripts, the contracts `job-v1` and `registry-v1`, their pages and their tests. In the files that stay:
   - the hash, the encoding and the timestamp have a home in the product (`basics.py`), with the same bodies, so that no id of a recorded thing changes;
   - the conversation knows one kind of project, a person's own;
   - the two servers lose the routes for plans, approvals, jobs, attempts and notes on venues, the option `--jobs` and the two reserved project names;
   - there is one page for every server: the pages "Attempts", "Computations and checks" and "Review desk", the dialog for delegating and the branches for the frozen page are gone, and so is the mark that hid them;
   - the graph loses the edge types `replayed_by` and `attempted_by` and the authority `verifier`. The rule table is `mf/graph-rules/2`. Its table of dimensions is the one of a shared record: the five dimensions that only an assessment in the registry had, and the rule by which such an assessment disputed what MathHarness owns, went with the registry.
   - in Your notes the decisions accept, investigate and reject and the row of filters went: they existed for a worker's result. The Partner's context no longer explains workers; a turn records `context_version` 2.
3. **Old addresses and old stores keep working.** An address of one of the three pages leads to the Workbench stage that took its place. A store made earlier keeps its table for audits; it is not read and not removed.

## Why a copy of everything, not the laboratory's files alone

The laboratory is not a separate block. It stands on the product in about forty places: the conversation, the two servers, the graph, the page. A laboratory that used the installed product would break with every change inside the product, and the product would have to keep its inner parts still for a hidden repository. A copy has neither problem.

**What it costs.** The laboratory carries the product as of 28 December 2026 and does not follow it. An improvement here does not reach it. Bringing it onto a newer product would be work of its own.

**One limit of the move, tried.** A job records the hash of the `mh` program it ran with, and that file names the folder of its environment. In another folder, an earlier job can be listed and read; checking or admitting its result again is refused as stale, and a job that was queued before does not run. The same happened before whenever an environment was rebuilt.

## What stayed in Math Factory, and why

- **`mathfactory dev`**, without `--jobs`: named projects, read-only, on a fixed port. The tests use it, and so does someone who works on the page.
- **The two public examples** as test material and in the guide's pictures.
- **An empty table** in stores made before this record.
- **The earlier decision records** on the laboratory (0003 to 0012 and the passages in later ones). They are records of their time and are not rewritten. What they describe as implemented is implemented in the laboratory's repository.

## Ways not taken

| Way | Why not |
| --- | --- |
| A folder for the laboratory inside this repository | Still one repository with two things in it. The owner wants one product. |
| The laboratory's files alone, using the installed product | The product's inner parts would become a promise to a hidden repository. |
| Delete without a new repository | Only the history would lead back. The laboratory is to continue. |
| Leave it | A product that carries a sample. |

## Consequences

- About a quarter of the Python code and seven test files left the product.
- A feature for everybody made from a piece of the laboratory (the frozen page as a file to send, a capture) would be a product decision with a design of its own.
- **What a person can see of it:** Your notes has no row of filters, the research process of a note has no step *Decision* (it had no action) and its sentences name no job or review request, and a server without settings says so in Settings instead of hiding the entry. A project named `erdos` or `five` (the name in its `mh.toml`, else its folder's), opened with the Partner, is now the project of that name and no longer `erdos-2` or `five-2`. What was kept under the numbered name stays in the store and is not listed: earlier conversations, notes and decisions. Tried with one such project.
- The graph and the Workbench of the two examples and of two stand-in projects were compared before and after: equal, apart from the rule table.
- A test (`tests/test_one_product.py`) holds lists of the laboratory's names and files and fails when one comes back. It also pins the hash, the encoding and the id of a work item.
