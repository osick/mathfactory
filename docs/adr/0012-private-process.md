# ADR 0012 — A private research process on a registry capture

Accepted for the local partner and review UI. Extends ADRs 0005, 0009, 0010 and 0011.

## Project boundary

An explicit `--capture` launch opens a loopback, bearer-authenticated application for that one capture. The default reader and two-example chat never read the private registry. The selected `tmp/review.catalog` names the capture. *(Until 28 December 2026 the launch carried the name of the pilot project and insisted on its campaign. Since then it is `--capture NAME`, for any capture a person makes.)* The read-only registry (`registry/store.py`) validates content hashes. We use the same capture view (`offline.py`) as the private export, including selected text sources, claim checks, history and the limited review summary. Anyone with the launch link can read this material. Restart for a new selection. The captured snapshot and review summary stay fixed for the session.

## Providers and consent

*(The providers, `--providers` and the ACP bridge in this paragraph held until 24 December 2026; [ADR 0025](0025-pi-everywhere.md) replaced them.)* [Chat](../../src/mathfactory/partner/chat.py) retains one active inference across the owner session. Browser users choose a provider separately from the mathematical role. Qwen uses the local ACP worker by default. Terminal mode remains local. The owner can opt into native CLI operation with `--providers` or configure an absolute executable per provider. An explicit ACP bridge takes precedence over a native CLI. No installation, account setup or model selection inside third-party tools is performed.

External prompts require a preview. The server signs the project, revision, full turn, exact task text, invocation and executable digest with a launch-specific key. Submission recomputes the signature under the session lock. A reused turn ID cannot dispatch twice. This protects against stale previews. The bearer remains an owner capability and can initiate and confirm a preview.

*(Until 24 December 2026; replaced by [ADR 0025](0025-pi-everywhere.md).)* The provider client started each adapter in a temporary directory, restricts inherited environment variables and suppresses stderr. Native commands use stdin, restricted flags and a final text response. ACP v1 uses a new session, no client capabilities or MCP servers, ignores selected metadata, and rejects tool and permission requests. The adapter is trusted software running under the user's account. These controls provide no OS sandbox. A provider may add context or instructions, retain data or bill usage. Cancellation stops local handling and cannot recall transmitted content. No agent can submit an approval or a verification record through its reply.

## Scope of the process

The [process view](../../src/mathfactory/static/process.js) follows the selected record, joining each delegated attempt to its source turn. A claim can have several attempts. A manual job without a turn has no conversation ancestry. An imported claim review never establishes review of a new output.

The catalog worker (`partner/audit.py`) prepares a source index or direct dependency map only after approval. It runs synchronously on the immutable catalog. No project code or shell commands are evaluated. A separate comparison reads the catalog again and checks referenced blobs. A matching index establishes source consistency only. Independent mathematical replay and expert review remain separate work. The original captured MathHarness status is shown with its revision.

The private Partner database holds immutable audit outputs and their timelines, including unsuccessful comparisons. Decisions are appended separately against the observed artifact version. Accept keeps a private reference. Investigate leaves work open and returns to the conversation. Reject preserves the attempt. None of these actions publishes, merges, edits upstream files, or assigns mathematical status. Operational example jobs retain their existing queue and verification policy.
