# ADR 0009 — Local conversational Research Partner

Accepted for the first conversational milestone. See the original protocol proposal.

## Scope

Provide free conversation alongside a pinned statement, with role selection, visible context, streamed drafts, cancellation and a persistent note linked to its turn. Maintain a distinct application from the read-only research cockpit. The scripted prototype remains offline and separate. Natural-language delegation and canonical project changes are outside this milestone.

## Interaction boundary

The web client talks to a dedicated loopback FastAPI service, using authenticated HTTP requests for project data, prompt previews, turns, cancellation and saving notes. The CLI uses the same controller. One local process owns the private SQLite conversation store. A random capability in the browser launch URL fragment moves into tab session storage. The server checks authorization, Host and Origin and disables access logging. Anyone with the launch link can operate that session. Trust the OS account, installed Python packages and browser profile. This is a local development service for one owner. Never forward the port or share the link.

The controller implements a deliberately narrow text-only subset of [Agent Client Protocol v1](https://agentclientprotocol.com/protocol/v1/overview) over standard input and output. It initializes a fresh session per turn, sends one text prompt, accepts text updates for the matching session and consumes the final stop reason. There are no permitted agent tools, file requests, terminal operations, MCP servers or permission grants. A cancellation sends a session notification when possible and terminates an unresponsive worker. Unexpected messages fail the turn. No arbitrary ACP agent or remote transport has been enabled.

A Factory thread spans isolated processes. The controller supplies the selected role, up to two prior complete exchanges from that thread, the selected statement and proof, any user selection and the question. Prompt context is bounded. Full local history remains available for reading. Context preview uses the same builder as submission. Prior model output stays untrusted. Persist exact task text, pinned revision, model and adapter hashes, source turn IDs, partial replies and stop state. Only complete turns enter future context. A saved note is a bookmark on a particular answer, with no scientific authority.

## Shared workspace navigation

The authenticated app composes the standard cockpit with a Partner inspector. The same six research views, project graph, reader and review desk serve both modes. In chat mode the snapshot and attempt routes require the same capability as chat. Both pinned examples share one active worker slot. Requests select a project explicitly and cancellation requires a matching project and turn. Histories and notes are scoped to the pinned project revision. Imported review files remain browser-local. A private registry capture stays outside the HTTP application.

## Operational limits

The adapter uses the [offline Qwen profile](0007-local-model.md). Its synchronized seccomp filter additionally permits polling the ACP input pipe for cancellation. One interactive worker at a time has 60 CPU seconds, a 60-second response deadline and at most 128 generated tokens. Model startup repeats for each turn. The separate batch queue budget does not fund or schedule chat. No network model is called.

The browser polls the local transcript while a turn is active. The current implementation reads the project transcript as a whole, which suits short local trials. Long-running use will need pagination and incremental delivery. The server does not support concurrent owners. A restart marks unfinished turns interrupted. Only the two pinned examples are enabled. The subsequent [ADR 0010](0010-partner-delegation.md) covers owner-approved proposals for local built-in tasks.
