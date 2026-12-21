# Mersad roadmap

Mersad already works as a personal tool: private relay, phone notifications,
and a decision page with Yes / Reject / Write your command. The roadmap
keeps that core and grows only what users ask for.

## Now (public release)
- Clean public repo, MIT, Docker Compose, demo mode
- README with preview image, Arabic + English
- Launch post and first release

## Next
- Agent registry from `agents.json` with online/idle status
- Activity log and audit trail for every decision
- Approval policies (e.g. deploy always needs approval, reads never do)
- Verify PWA install UX on physical iOS and Android devices; manifest and network-only service worker are in the beta branch

## Later
- Simple workflows: agent A waits for approval, then agent B runs
- Validate and expand the beta Python SDK and stdio MCP adapter on real client devices
- Team roles for shared instances

## Non-goals
- No hosted cloud, no Firebase, no tracking. Self-hosted and private by design.
- No heavy framework rewrite: the relay stays dependency-free Python.
