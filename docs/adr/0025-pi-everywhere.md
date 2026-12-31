# ADR 0025 — One agent, pi, for questions, work and reviews

Status: **accepted** on 24 December 2026: the owner approved the design, which is kept privately. Built the same day. It replaces the providers of [ADR 0019](0019-settings-and-providers.md) and decision 5 of [ADR 0022](0022-partner-works.md).

## Context

The app had two systems side by side. For questions and reviews it started Codex or Claude Code; for orders it started pi. Settings had three programs to set up, and pi had to be installed and signed in to in a terminal. The owner chose one agent. After seeing what would be lost, the owner asked how to overcome it: the Claude plan, reviewers that compute, and the list of costs.

## Decision

1. **pi does everything that needs a model.** Questions, orders and an agent's review. The direct connections to Codex and Claude Code, the ACP exchange and the local Qwen model leave the Partner. `agents/worker.py`, `agents/verifier.py` and `agents/qwen.py` stay, because recorded runs pin them.
2. **One model, chosen by the person.** None is preselected, recommended or put first. A review asks for its model each time and does not take over the Partner's. The page says when the chosen model also wrote in the statement, as the commits of Keep name it.
3. **A question gets exactly the text shown.** pi runs in an empty folder without tools, skills, context files or a kept session. Its own instructions for a coding agent are replaced by one line, which the page shows with the text. pi adds the name of the model and of the empty folder. The yes is bound to the text, the version of the project and the model.
4. **A review is MathHarness's.** MathHarness makes the packet, starts the reviewer, judges the report, writes the record and books the cost. It starts pi through its own setting for further programs, `[hosts.pi]`, written into a **copy** of the project without the journal, the notes and the history. MathHarness itself is not changed, and neither is the project's `mh.toml`.
5. **A reviewer can compute.** It reads files and runs Python in the copy, without being asked each time. Everything else that pi.math would put to the person is refused.
6. **Two things come back from the copy:** the one new record, if it is this review by this program, and the line about its cost, also when the review failed. Any other new check stops it.
7. **The window brings pi along,** version 1.11.0, unchanged, on the window's own Node. A pi named in Settings goes first; in a browser it is the one on the `PATH`.
8. **pi signs in; the page is its form.** A key goes through Math Factory to pi and is stored by pi alone.
9. **A Claude plan needs an extension the person installs,** `pi-claude-bridge`, and a switch. It is the only further extension that is loaded. The app neither brings it along nor offers a sign-in with a Claude plan, because [Anthropic's terms](https://code.claude.com/docs/en/legal-and-compliance) do not permit that to other programs. For its models the app removes `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_BASE_URL` from pi's surroundings, because Claude Code would prefer them to the plan.
10. **Nothing old is lost.** Earlier answers stay readable with the name of who gave them. A settings file from before is read; its choices for Codex and Claude Code are dropped, and no model is made up from them.

## Ways considered

| Way | Why not |
| --- | --- |
| Keep the direct connections beside pi | Two systems, two setups, two sets of rules |
| pi installed by the person only | Node.js and npm before the first question |
| A review by the packet alone, without files or Python | The reviewer could not compute, and no cost was booked |
| `[hosts.pi]` in the project's own `mh.toml` | It names a path on one computer in a file that co-authors share |

## What was tried

| | |
| --- | --- |
| With pi 1.11.0 and MathHarness themselves, and a scripted model | A question, an order, a review that computes, its cost, Stop, a report without a verdict, a forged signature in the copy, a key saved through the page. |
| In a browser | Sign-in with a key, the choice of the model, a question and a review (`tests/test_orders_page.py`). |
| In the window, on a virtual display | A question answered by the pi of the package, without Node or pi on the `PATH` (`tests/test_desktop.py`). The Linux package was built, and its pi starts and loads an extension (`desktop/test/packed.js`). |
| With `pi-claude-bridge` 0.13.4 and a stand-in for Claude Code | pi.math's rules held beside it. This was a trial by hand, not a test in this repository. |
| Not tried | The macOS package. |

## Limits

- **Python in a review is not locked in.** *(Until 25 December 2026, see [ADR 0026](0026-sandbox.md).)* It can do what the account can. The page says so and asks once.
- **The cost is what pi reports,** from its own price list. For a plan it is calculated, not billed.
- **The record names pi and the model,** "pi (headless, blind)". It is a check by an agent and never a review by a person.
- **A statement is known to be by a model** only from the commits of Keep. What an agent wrote in a terminal is not recognised.
- **The time limit of an order does not hold for a question** (five minutes) or a review (up to half an hour).
