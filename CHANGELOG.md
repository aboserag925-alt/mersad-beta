# Changelog

## 0.3.0-beta.1 — public beta

- Explicit read, write and human-decision token roles; proxy identity is not authorization.
- Paginated pending decisions and Arabic/English mobile-friendly PWA.
- Verified status bound to a request digest and storage stream; mismatched IDs/payloads rejected and uncertain delivery never retried automatically.
- Independent Python SDK and optional read/write-only stdio MCP adapter.
- Disposable, one-command local demo with all three human decisions and no real external actions.
- Automated HTTP, SDK, MCP, browser, Docker/restart, demo and candidate-package checks.
- Candidate artifacts and SHA-256 checksums prepared in private CI; no publishing automation.
- Isolated device acceptance report, Windows CI and rollback/migration rehearsal for legacy SQLite history.
- Public docs: `docs/TESTING.md` replaces the internal device-acceptance notes, and `docs/LAUNCH.md` is now a release-status page.

**Upgrade note:** tokenless tailnet access is removed. Events without historical request digests cannot produce a verified receipt or be safely retried. Start new operations with fresh IDs. The live pilot is not migrated automatically.

**Not in this beta:** native phone push, per-agent role isolation, external agent execution, verified onboarding on physical devices, or automatic deployment.
