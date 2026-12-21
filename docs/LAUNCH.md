# Release status — v0.3.0-beta1

Mersad v0.3.0-beta1 is the first public beta: a self-hosted approval inbox that a person can use today, with the limits listed below stated plainly.

## Working in this version

- Role tokens: read, write and human decision are separate, and proxy identity headers never grant a role.
- Paginated pending feed and a mobile decision page in Arabic and English, installable as a PWA.
- Verified status: every request is bound to a request digest and to the storage stream, so a mismatched or uncertain response is never treated as an approval.
- Python SDK and an optional stdio MCP adapter with read and write capability only; the adapter refuses to start with a decision token.
- Disposable one-command local demo that records approve, reject and command without executing anything.
- Docker Compose deployment that publishes only to host loopback.
- CI covers HTTP, SDK, MCP, browser, Docker restart, the local demo, a migration fixture from v0.2 and a Windows platform run.

## Beta limits

- No background push. The decision page is a foreground inbox; no notification service is included.
- No per-agent isolation: roles are relay-wide. Use a separate relay for a group of agents you do not trust.
- Mersad never executes anything. An approval is a recorded human response; the calling workflow binds and enforces its own operation.
- No package on PyPI; install the SDK from a source checkout.
- Physical iOS and Android onboarding is not verified in this release, and a CI viewport is not a device result.
- The Windows CI job is a platform test, not a device acceptance result.

## Upgrading from v0.2

Tokenless tailnet access is removed: every API request must present its role token, and the decision page asks for the read and the decision token. Events created before request digests existed stay visible in the old feeds, but their status is `unverified_legacy`, so they cannot produce a verified approval. Start new operations with fresh IDs.

## Next

[ROADMAP.md](ROADMAP.md) lists what comes after the beta. [TESTING.md](TESTING.md) shows how to verify every claim above on your own machine.
