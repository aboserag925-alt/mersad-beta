# Testing Mersad

Everything below runs on your own machine. Only the last section needs a phone, and only against a relay that is yours.

## Requirements

- Python 3.10 or newer. The relay, the SDK and the tests use the standard library only.
- Node.js 22 with Playwright 1.56 for the browser smoke test.
- Docker for the Docker smoke test.

## Automated tests

```sh
python -m unittest discover -s tests -v
```

28 tests cover the HTTP contract (role tokens, pagination, stale revisions and streams), the SDK (receipts, digests, uncertain delivery, idempotent retry), the v0.2 to v0.3 migration fixture and the local demo. Every fixture runs on loopback with disposable tokens.

Expected: `OK` with 28 tests, in about 15 seconds.

## Disposable local demo

```sh
python demo_local.py
```

It prints a loopback URL and two disposable tokens. Open the URL, connect with the tokens, then approve, reject and write a command on the three fictional requests. Nothing is executed, nothing is sent anywhere, and Ctrl+C deletes the temporary database.

Scripted check without a browser:

```sh
python demo_local.py --self-test
```

Expected: `PASS: disposable demo, approve/reject/command, no external actions`.

## Browser smoke test

```sh
npm install --no-save --no-package-lock playwright@1.56.1
npx playwright install --with-deps chromium
node tests/browser-smoke.cjs
```

It drives the mobile decision inbox end to end: pending list, one approval, safe Markdown rendering, language switch, no cached credentials, fail-closed behavior while offline, and desktop width. `node tests/demo-capture.cjs` writes screenshots and a short recording to `demo-artifacts/`.

## Docker smoke test

```sh
sh tests/docker-smoke.sh
```

Builds the image, runs Compose with disposable tokens, approves a request, restarts the container and checks that the decision survived. Do not run it on a machine that already has a relay on port 8874.

## MCP adapter smoke test (optional)

```sh
python -m pip install '.[mcp]'
python tests/mcp-smoke.py
```

Confirms the stdio adapter exposes only request, notify and status, and refuses to start when a decision token is present.

## Device preflight

```sh
python tools/device_preflight.py
```

Runs the demo self-test and the full suite in an isolated child environment with every `MERSAD_*` variable removed, then prints a JSON report: OS, Python version, a reproducible source fingerprint and the status of each check. It prints no paths, host names, addresses or tokens. Add `--require-mcp` to fail when the optional MCP package is missing.

Expected: `"overall": "pass"`.

## Manual check on a phone

Run a relay of your own (fresh database, separate port), publish it with `tailscale serve`, and open the decision page over HTTPS on the phone. Enter the read token and the separate decision token. Check that:

- the three buttons record the decision and the history updates;
- reload and Disconnect both clear the tokens;
- with the network off, the page says it cannot decide instead of showing stale approvals;
- optionally, install it from the browser menu and confirm a new session still asks for both tokens.

Report the platform, the browser and the exact commit you tested. A CI Chromium viewport is not a physical-device result.

## Reporting a problem

Open an issue with the platform, the exact commit, the steps and what you saw, using fictional requests and disposable tokens. Never paste real tokens or private URLs. Security problems go through GitHub Security Advisories instead; see [SECURITY.md](../SECURITY.md).
