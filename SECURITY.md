# Security

Mersad is built for one private network. Treat everything below as a requirement, not as advice.

## Keep it on the tailnet

- The native relay binds to `127.0.0.1` by default. Publish it with `tailscale serve`, never with `tailscale funnel`.
- Do not expose the port to the internet, to a LAN, or through a reverse proxy, and do not port-forward it.

## Identity and roles

Tailscale secures transport and network access; it does not assign Mersad roles. Every API request must present its own bearer token. The relay never grants permissions from `Tailscale-User-Login` or other proxy headers. The decision page requires the read and decision tokens, retained only in memory until disconnect or reload. Do not share the decision token with publishing agents.

The Docker container listens on its container interface because Docker's published port cannot reach a container loopback listener. Compose publishes only to host loopback. Do not attach untrusted containers to its network, change the host port binding, use Funnel, or publish the container port directly.

## Tokens

- Three distinct tokens, 32 to 128 URL-safe characters (`openssl rand -hex 24`).
- The relay reads them from the environment, never writes them anywhere, and never logs them.
- Keep them out of git: `.env` is ignored, and `.env.example` holds empty placeholders only.

## Agent integrations

Agents receive read/write tokens only, never the human decision token. The SDK checks the stream and request digest before trusting status, never automatically resends an uncertain write, and does not execute decisions or written commands. Roles are relay-wide, not per-agent isolation. See the integration guide for caller-side execution constraints and legacy request migration.

## Installed web app

The PWA service worker does not cache API data, credentials, or approvals. It provides a static unavailable page for offline navigation only. The page clears in-memory tokens when disconnected or left, and disables approval controls whenever freshness cannot be established. Background mobile notifications are not part of this release.

## Data at rest

Events and decisions live in one SQLite file. The relay sets `umask 077`, so the database is created readable by your user only. Delete the file to erase everything.

## Reporting a vulnerability

Use GitHub Security Advisories on this repository for a private report. Please do not open a public issue for a security problem.
