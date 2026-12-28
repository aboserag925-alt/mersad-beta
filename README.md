# Mersad مرصاد

**Approve your AI agents from your phone.**

[العربية](README.ar.md)

![Mersad decision page](docs/preview.png)

[Watch the actual short demo](docs/demo.mp4) · [Practical integration examples](docs/USE_CASES.md)

[![CI](https://github.com/aboserag925-alt/mersad-beta/actions/workflows/ci.yml/badge.svg)](https://github.com/aboserag925-alt/mersad-beta/actions/workflows/ci.yml) [![MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE) ![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![Beta](https://img.shields.io/badge/status-v0.3.0--beta1-orange)

Mersad is a small private relay for people who run several AI agents at once. Agents publish events to it; the events appear in your phone’s open decision inbox, and you answer with one tap: **Yes**, **Reject**, or **Write your command**. No Firebase, no third-party push service, no cloud account. The relay runs on your own machine and reaches your phone over your private Tailscale network.

## The problem

Running Claude, ChatGPT, a local coding agent and a home-server agent side by side means approvals are scattered across chat windows. It is easy to miss the one that is waiting, and the agent that needed a yes five minutes ago just sits there.

Mersad gives those agents one inbox with one rule: an approval waits for you, and the first decision is final.

## How it works

1. The relay runs on loopback (`127.0.0.1`) and keeps events in SQLite.
2. `tailscale serve` publishes it to your own devices over HTTPS on your tailnet. It is never exposed to the internet.
3. An agent publishes an event with the write token.
4. You open `/decisions` on your phone and answer: **Yes**, **Reject**, or a written command.
5. The agent reads the decision back from the same API as JSON.

## Requirements

- Python 3.10 or newer (tested on 3.10–3.13). The relay uses the standard library only, so there is nothing to install.
- Tailscale on the machine running the relay and on your phone, with Serve enabled.
- A current browser on the phone (Safari, Chrome or Firefox) for the decision page.

## One-command local demo (Windows / Linux / macOS)

Download or clone the repository, open a terminal in the project folder, and run. On Windows, use `py demo_local.py` if `python` is unavailable.

```sh
python demo_local.py
```

Open the displayed loopback URL and use the **disposable demo tokens** shown in the terminal. Three fictional requests are ready for approval, rejection or a written note. No real agent is connected; no action or notification is executed. Stop with Ctrl+C to delete the temporary database. No Tailscale, Docker or dependency installation required for this local demo.

See the [release status](docs/LAUNCH.md), [how to test it yourself](docs/TESTING.md) and the [changelog](CHANGELOG.md). This independent public beta is for evaluation: physical-phone testing and live integrations are not yet verified.

## Quick start

Generate three distinct tokens and start the relay:

```sh
export MERSAD_READ_TOKEN=$(openssl rand -hex 24)
export MERSAD_WRITE_TOKEN=$(openssl rand -hex 24)
export MERSAD_DECISION_TOKEN=$(openssl rand -hex 24)

python3 server/relay.py --db ./mersad.sqlite3 --port 8874
```

Publish it to your tailnet only:

```sh
tailscale serve --https=8444 http://127.0.0.1:8874
```

Then open `https://YOUR-MACHINE.ts.net:8444/decisions` on your phone. Enter the read and decision tokens. They stay only in browser memory; reload or Disconnect clears them. Tailscale access alone does not authorize a role.

## Install on phone or desktop (PWA)

Open the decision page via the private HTTPS Tailnet URL. In supported browsers choose **Install app** or the browser's install/add-to-home-screen menu. On iPhone use Safari's Share → Add to Home Screen when available. The installed app still requires the read and decision tokens each new session. No approval or token is cached by the service worker; when the connection fails, the app cannot approve requests. The PWA is a foreground inbox, not a background push notification service.

## Publish an event

```sh
export MERSAD_WRITE_TOKEN=...   # the same token the relay is running with

python3 server/publish.py --url https://YOUR-MACHINE.ts.net:8444 \
  --id deploy-1 --title "Deploy?" --body "Ship v2 to production?" --approval-ttl 600
```

Or from any language, with plain HTTP:

```sh
curl -X POST https://YOUR-MACHINE.ts.net:8444/v1/events \
  -H "Authorization: Bearer $MERSAD_WRITE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"id":"deploy-1","title":"Deploy?","body":"Ship **v2** to production?","approval_ttl":600}'
```

`id` is stable: publishing the same id with identical title/body/TTL returns `duplicate: true`; changed content or TTL is rejected with HTTP 409. Legacy unbound requests cannot be reused. Never use one ID for two occurrences. `approval_ttl` (30 to 1800 seconds) turns the event into a decision that expires if you do not answer in time. Event bodies accept light Markdown (`**bold**`, `` `code` ``, line breaks).

Read decisions back:

```sh
curl -H "Authorization: Bearer $MERSAD_READ_TOKEN" \
  "https://YOUR-MACHINE.ts.net:8444/v1/decisions?after=0"
```

## One-command SDK installation

From the downloaded source, in an isolated Python environment:

```sh
python -m pip install .
```

This installs the SDK only; the relay runs directly from source. No package is published to PyPI.

## Integrate your agents

The independent Python SDK and optional local MCP adapter let agents request human review and verify an exact receipt without obtaining decision permissions. See [Agent integrations](docs/INTEGRATIONS.md).

## Configuration

| Variable | Needed | What it does |
| --- | --- | --- |
| `MERSAD_READ_TOKEN` | yes | Read the event feed and the decisions feed |
| `MERSAD_WRITE_TOKEN` | yes | Publish events |
| `MERSAD_DECISION_TOKEN` | for the decision page | Record a decision from the page |
| `MERSAD_URL` | `demo.py` only | Where the demo publishes (default `http://127.0.0.1:8874`) |

Each token must be 32 to 128 URL-safe characters and all three must differ; the relay refuses to start otherwise. See [`.env.example`](.env.example).

Flags: `--db` (SQLite file, default `mersad-pilot.sqlite3`) and `--port` (default `8874`).

## Docker

```sh
cp .env.example .env      # fill in three tokens
docker compose up -d
```

The container publishes only to `127.0.0.1:8874`, so `tailscale serve` is still the part that puts it on your tailnet.

### Upgrading an existing deployment

The container runs as uid/gid 10001, not root. A `mersad-data` volume created by an earlier image is owned by root, so the new image exits at startup with `sqlite3.OperationalError: unable to open database file`. Fix the volume's ownership once, before starting the new image:

```sh
docker compose run --rm --user root --entrypoint sh mersad -c "chown -R 10001:10001 /data"
docker compose up -d --build
```

A fresh volume needs no extra step.

## Demo data

```sh
MERSAD_WRITE_TOKEN=... python3 demo.py
```

Seeds three example events, two of them waiting for an approval. The browser polls while open; this version does not provide background OS push notifications.

## Security

Mersad belongs on your tailnet. Native mode binds to loopback by default; Docker publishes only to host loopback. The relay requires role-specific bearer tokens and never trusts proxy identity headers. Do not expose it directly to the internet. Read [SECURITY.md](SECURITY.md) before you deploy it.

## Project layout

```
server/relay.py       the relay: events, approvals, decisions, SQLite
server/publish.py     small client for agents
server/web/           the decision page, Arabic and English
demo.py               demo data
tests/                tests
```

## Tests

```sh
python3 -m unittest discover -s tests -v
```

CI also runs the isolated Playwright browser smoke test and a disposable Docker Compose smoke test including restart recovery. Do not run the Docker smoke script on a machine with an existing relay on port 8874.

## License

MIT. See [LICENSE](LICENSE).
