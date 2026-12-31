# Run modes and storage

[Development](README.md) · [Setup and clean checkout](setup.md)

An installed Math Factory reads any MathHarness project with `mathfactory open` and checks its surroundings with `mathfactory doctor`. It keeps its notes in the user's data folder. With `--partner`, each project's folder there also holds its `partner.sqlite` (conversations, saved notes and decisions; [ADR 0016](../adr/0016-partner-on-any-repository.md)) and `copies/`, one clone per conversation in which the Partner works, deleted by Keep or Discard ([ADR 0022](../adr/0022-partner-works.md)). See [install and open a project](../guide/install.md).

| Command | What it does |
| --- | --- |
| `mathfactory open [FOLDER]` | The Workbench on a MathHarness project and on the projects opened before. Behind a private link. |
| `mathfactory open --partner [FOLDER]` | The same with the Partner: conversations, notes and decisions, and the Partner at work in a copy. The private link confers owner access. |
| `mathfactory doctor [FOLDER]` | Checks the surroundings: Python, MathHarness, Git, Lean, pi, the sandbox. |
| `mathfactory dev --project ID=PATH` | A read-only server on the named folders, without a private link. For development and for the tests. See [setup](setup.md). |

The laboratory (local workers on two pinned examples, a registry of captures with its review desk and frozen pages) lives in a private repository of its own since 29 December 2026 ([ADR 0029](../adr/0029-laboratory-in-its-own-repository.md)). Math Factory has no command for it.

## Storage and privacy

Math Factory writes into the user's data folder (`MF_DATA`, or the platform's convention) and, through MathHarness and Git, into the project itself. Nothing is kept in the checkout. Back up the data folder before cleaning it. Do not serve it.

| In the data folder | Purpose |
| --- | --- |
| `settings.json` | The model chosen in Settings and where pi is. No key. |
| `projects/NAME-KEY/project.json` | A project opened before: its folder and name. |
| `projects/NAME-KEY/partner.sqlite` | With the Partner: [conversations](../../src/mathfactory/partner/chat.py), saved replies, notes and decisions. Unsaved drafts exist only in the open tab. |
| `projects/NAME-KEY/copies/` | One clone per conversation in which the Partner works, deleted by Keep or Discard. |

Shared records (a review, a statement of authorship, a publication) are files in the project, committed with it ([ADR 0017](../adr/0017-shared-records.md)).

A development checkout keeps its environment under the Git-ignored `tmp/` (`tools/dev-setup.sh`): `venv/`, the pinned MathHarness, and the two public examples in `projects/` as test material.

The browser address and tab title contain project, area and statement identifiers and statement titles. They stay in the local browser history. They never contain the launch capability, statement text or chat content. Clear the history of a shared machine after private work.

## Verification

Run `ruff check src tests tools`, `ruff format --check src tests tools`, `mypy` and `python -m pytest -q`. Read the skip count. Follow the [development checks](setup.md#development-checks) for live examples, Firefox and coverage. CI enforces the same checks and an 80% coverage gate on the full suite. [Documentation links](../../tests/test_docs.py) are checked by the unit suite. Set `MF_FIREFOX` to the Firefox executable for the [browser tests](../../tests/test_files.py). [Chat tests](../../tests/test_chat.py) exercise authorization and isolation. [Live tests](../../tests/test_live.py) cover the real adapter. A passing demo test says nothing about a live model's mathematical accuracy.
