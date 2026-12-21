# Device acceptance — isolated first

For maintainers testing isolated deployments. Do not change production services, run external agent actions, or send notifications without authorization.

## A. Verify the candidate and run locally

1. Download the candidate artifact for the exact reviewed GitHub CI run. In a newly created directory, verify every file against its SHA256SUMS file before unpacking the project source ZIP. On Linux use `sha256sum -c SHA256SUMS`; on Windows compare each value with `Get-FileHash -Algorithm SHA256 -LiteralPath <file>`. The checksum file is not a signature; use only the artifact from the official repository.
2. Extract the source to a new folder, never over a live project. Open the extracted `mersad` directory. Use Python 3.10+ and, if installing the optional MCP dependency, a new virtual environment. Do not give this process live MERSAD_* variables or a decision token.
3. Run:

```sh
python tools/device_preflight.py
```

If the optional MCP SDK is already installed in this isolated environment, the preflight runs its local stdio smoke test. For a required MCP check, use `python tools/device_preflight.py --require-mcp`. It does not install anything or use the network apart from temporary loopback fixtures. All existing MERSAD_* environment values are removed from the child processes. It prints a sanitized JSON report (OS, Python version, code fingerprint, test status) and exits nonzero on failure. No host name, IP, tokens, user path or real event contents are included. The source fingerprint is reproducible across CRLF and LF checkouts for the selected source files, not a signature.

4. Return the report separately for each target device. A runner result is not evidence of a physical-device result.

## B. Local browser and physical-phone acceptance

Run `python demo_local.py` on each computer; enter disposable demo tokens only in its local browser. Check English and Arabic, the three responses, refresh/disconnect and that the demo exits without leaving a real service.

For physical Android/iOS, use an isolated HTTPS fixture on a private Tailnet only after the maintainer approves the network setup. Do not reuse the currently running service, change its Tailscale configuration, or enable Funnel. Choose a separate fixture URL and database. Verify install/home-screen behavior, fresh data, offline failure, resume, and one recorded human decision. Verify that the device uses a separate temporary decision token, never exposed to an agent or shared report.

A physical installation needs a person holding the phone; the CI Chromium mobile viewport is not a substitute. Report platform/browser, exact candidate, passed/failed steps, and whether it was tested on a physical device. Do not include secret values or network URLs.

## C. Existing notification publisher (personal deployment only)

If an existing notification service is in use, keep it as the **single** notification publisher; Mersad is the monitoring and decision UI. This independent public-beta relay intentionally has no push publisher, and the PWA has no background notification implementation.

Before changing the personal deployment, inspect the latest confirmed live notification service version and its existing notification mechanism. Avoid setting a second browser, Mersad or SDK push sender. Use isolated simulated event identifiers to prove duplicate/retry handling; adopt a stable identifier bound to source stream, event ID and request digest where available. Validate caps/backoff and no retry storm using a fake sender, not the real topic. Never read or report the configured topic or token value.

Only after these checks and explicit agreement for a real notification test, send one agreed test event through the existing publisher and verify exactly one receipt on the physical phone. No real push test is required for the independent open-source demo; do not claim background push as a public-beta feature.

## D. Upgrade rehearsal and rollback

The automated migration test starts with a v0.2 database, makes a consistent SQLite backup, upgrades its isolated copy, verifies that history survives but legacy approvals remain unverified, and proves that fresh requests work. The original fixture remains unchanged. This is not a real production backup.

Before a real cutover: coordinate a maintenance window, stop new submissions, make a consistent SQLite backup using SQLite backup tooling (copying only the main DB while WAL writes are active is unsafe), preserve old version/config locally without storing tokens in Git, test the backup copy with the candidate, and reconcile pending legacy request IDs. Restore only via an approved rollback plan after accounting for new decisions; never replace the live DB blindly. No migration is automated on the existing service.

## Evidence gates

- [ ] Linux server physical acceptance report
- [ ] Windows laptop physical acceptance report
- [ ] Actual phone install and decision report
- [ ] Live agent read/write-only adapter onboarding, decision token withheld
- [ ] Existing notification publisher dry-run proof, then agreed single real notification
- [ ] Maintainer approval before production cutover
