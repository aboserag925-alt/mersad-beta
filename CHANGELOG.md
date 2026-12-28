# Changelog

## Unreleased

- `publish.py` no longer sends the write token through environment proxies.
- JSON replies carry `X-Content-Type-Options: nosniff`.
- `POST /v1/events` and `POST /v1/decisions` ignore query strings; `GET /v1/decisions?after=-1` returns the newest 50 decisions, so a fresh panel starts from the latest ones.
- The container runs as uid/gid 10001 instead of root.
- CI tokens are read-only, and the test job covers Python 3.10 to 3.13.

**Upgrade note:** the container no longer runs as root. A `mersad-data` volume created by an earlier image is owned by root, so the new image exits at startup with `sqlite3.OperationalError: unable to open database file`. For an existing deployment, fix the volume's ownership once before starting the new image:

```sh
docker compose run --rm --user root --entrypoint sh mersad -c "chown -R 10001:10001 /data"
docker compose up -d --build
```

A fresh volume needs no extra step.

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
