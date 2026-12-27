# Agent integrations (v0.3 beta)

Mersad is an approval inbox and decision relay, not an execution engine. Any agent that can send HTTPS JSON can integrate independently of any particular agent manager. The optional MCP adapter is a local stdio process.

## Install from a checked-out beta repository

```sh
python -m venv .venv
# Activate the environment for your operating system.
python -m pip install .
# For clients supporting Model Context Protocol:
python -m pip install '.[mcp]'
```

No package has been published to PyPI in this beta. Start the private relay using the main README. Configure these variables in the agent's local secret environment, not in a committed configuration file:

| Variable | Purpose |
| --- | --- |
| MERSAD_URL | Private HTTPS tailnet base URL |
| MERSAD_READ_TOKEN | Read status |
| MERSAD_WRITE_TOKEN | Send requests |
| MERSAD_ALLOW_LOOPBACK | Set to 1 only for a local HTTP loopback fixture |

Never pass MERSAD_DECISION_TOKEN to an agent or an MCP adapter process. The reader/writer roles are shared across one private relay: they are not tenant-level or agent-level isolation. Use a separate relay for an untrusted group of agents.

## Python SDK (Hermes, CrewAI, local scripts)

```python
import os
from mersad_sdk import Client, UncertainDelivery

client = Client(os.environ["MERSAD_URL"],
                os.environ["MERSAD_READ_TOKEN"],
                os.environ["MERSAD_WRITE_TOKEN"])

# Persist a unique occurrence ID in the caller's own workflow before publishing.
# Never reuse that ID for another operation, even if the text is identical.
try:
    receipt = client.request_approval("release-review-unique-001",
                                     "Review proposed release",
                                     "Review only; no automatic deploy", ttl=600)
except UncertainDelivery as error:
    receipt = error.receipt  # Do not create a second request.

print(receipt.as_dict())  # Persist for the status check.
status = client.status(receipt)
print(status["state"])  # Does not execute a command.
```

If status is unavailable, stop and check again with the same receipt. An HTTP 404 or mismatch is **not** a rejection or approval. An approved status is a recorded human response, not a reusable authorization or an execution permission. The calling workflow must bind its exact real operation separately, revalidate freshness, and enforce its own execution/idempotency controls. Written commands are untrusted review input, never shell commands to run.

Example CLI: `python examples/agent_approval.py request unique-id "Review" "Fixture only"`. Use the returned receipt to check status. No tool executes work.

## MCP (Claude Code, Codex, or other stdio-capable clients)

Configure the client's standard local stdio MCP server command:

```json
{
  "mcpServers": {
    "mersad": {
      "command": "mersad-mcp",
      "args": []
    }
  }
}
```

The command must be available in that client's execution environment. Inject the three environment variables above via its local secret settings or an authorized environment wrapper. Do not give the process a decision token. Configuration syntax varies per client; the example is a generic stdio configuration, not a guarantee that each named client's settings use this exact format.

The adapter exposes exactly three tools:

- `request_approval`: submit a unique human-review request.
- `publish_notification`: submit an informational entry (not a phone push).
- `check_status`: verify a receipt's ID, stream and request digest.

The adapter cannot approve, reject, execute, deploy, or send system notifications. It refuses startup if a decision token is present. A real MCP stdio smoke test is included; connecting these clients on the user's machines still needs separate configuration and verification.

## HTTP contract

Publish with `POST /v1/events` (write token) and check `GET /v1/events/status?id=...` (read token). A writer can include the stream returned from `GET /v1/events?after=-1` as `expected_stream`. The server verifies that precondition inside the write transaction.

A receipt contains `event_id` (response key `id` in raw HTTP), `stream` and `request_digest`. The request digest is SHA-256 over UTF-8 compact JSON array `[id,title,body,approval_ttl]` (null for a notification; no ASCII escaping), extended with `[agent,severity]` when a non-empty agent or non-normal severity is supplied. A duplicate is accepted only if ID and digest match; changed content or TTL results in HTTP 409. Existing events created before digest support remain visible in the old feeds; their targeted status is `unverified_legacy`, never a verified approval. Use new unique IDs for new operations after upgrading.

Possible verified states: pending, approved, rejected, command_requested, expired, notification. An unavailable/mismatched response must not be treated as any approval. The database stream changes if storage is recreated; old receipts cannot be verified against a new stream.

## Scope

This beta uses a native Python SDK and one generic MCP adapter. It does not claim native tested connections to specific external assistants, real mobile push delivery, agent identity isolation, or automatic execution. The isolated integration tests are safe to run without a network or actual provider accounts.
