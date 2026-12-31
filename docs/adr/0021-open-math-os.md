# ADR 0021 — Open Math OS beside Math Factory

Status: **proposed** on 20 December 2026. The owner asked to consider an explicit integration before the public release. **Step 2 is built** in another form than first proposed, in pi.math, after the owner approved its design, which is kept privately, on 23 December 2026. Steps 1 and 3 stay proposed.

## Context

[Open Math OS](https://www.openmathmodel.org/about/) is the hosted platform of the SAIR Foundation's Open Math Model initiative, launched in October 2026: teams get open models, chats, files and a cloud machine per project, with Lean and computer algebra. Access is by application, and compute is free for approved teams. Its users are the researchers Math Factory is for.

The two do different things. Open Math OS gives models, machines and a team. Math Factory and MathHarness keep what is established, on which evidence, and what is missing until publication. An integration should say that, not compete.

What can be connected, from the platform's [API documentation](https://os.openmathmodel.org/v1/doc) (version 0.71.0, read on 20 December 2026, not tried with an account):

- **Model API:** the team's models behind an OpenAI-compatible and an Anthropic-compatible address, with a key per project that counts in the team's quota.
- **Platform API:** projects, files, chats, a GitHub connection, with a key that acts as the user.
- **MathHarness already uses it:** `mh review <id> --via openmath` asks the agent of a project there for a blind review. Math Factory does not offer it yet.

## Proposal, in this order

1. **Agent review through Open Math OS.** Add *Open Math OS* beside Claude and Codex under *Ask an agent to review*. MathHarness does the work; Math Factory offers it when `mh.toml` names the team and project, and says that the review packet leaves this computer. Small.
2. **Open Math models as the working Partner in pi.math** (built, 23 December 2026; the design is kept privately). pi.math offers the platform's models in pi: the mathematician gives the key of one project with `/login`, and the models work under pi.math's unchanged rules, with pi running every tool on this computer. A team with these models can work without another subscription. For pi in the terminal; the window gets them when its Partner runs pi.math. This replaces the first proposal, a module of Math Factory's own that sends one text and gives the model no tools.
3. **A guide, "With Open Math OS":** keep the project in a Git repository, open it here, work on it there through the platform's GitHub connection, run MathHarness on both sides.

The platform also has guides to connect [Claude Code](https://os.openmathmodel.org/v1/doc/claude) and [Codex](https://os.openmathmodel.org/v1/doc/codex) themselves, which it calls experimental. The Partner cannot use that for Codex, because it starts Codex without the user's configuration; for Claude Code it is not tried.

Not proposed: copying files with the platform key, because that key can do everything its owner can; and running Math Factory inside their cloud machine, because the private link is made for one computer.

## To be decided

- **The keys.** ADR 0019 stores no secret. Step 1 needs the **platform key**, which acts as its owner in every team; MathHarness reads it from `OPENMATHMODEL_PLATFORM_TOKEN`. Step 2 needs only a **model key** for one project, the smaller risk: pi keeps it in its own key file after `/login`, or reads `OPENMATHOS_API_KEY`; pi.math stores nothing and never reads the platform key. Proposed for step 1: Math Factory does not store the key and only says whether it is there. The window started from the desktop does not see a terminal's variables, so a key it needs has to be in a file of the user's own or the system's keyring.
- **An account.** The code of step 2 is tested without an account. No message was sent to the platform by this work.
- **The terms.** The [terms page](https://sair.foundation/terms) could not be read by a program. The owner reads them before the first release that names the platform, above all on use by other programs.
- **The name.** Math Factory is not affiliated with SAIR and must say so wherever it names the platform.

## Consequences

- One more provider whose API changes fast; its part stays in one module, with recorded answers in the tests.
- Text leaves the computer only after the same preview and Send as today.
- If the platform disappears, nothing in a project depends on it.
