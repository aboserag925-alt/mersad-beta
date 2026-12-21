# Mersad public beta — release checklist (draft)

This independent beta is for evaluation. Do not distribute real deployment configurations or credentials.

## Preview

```sh
python demo_local.py
```

Open the displayed loopback URL and enter the disposable demo read/decision tokens. Try Approve, Reject and Write command. They only record fictional decisions. Stop with Ctrl+C; the temporary database is removed. No account, Tailnet, Docker, real token, or dependency installation is required for this demo. It is not a phone background-push test.

The browser CI job captures the same isolated demo as mobile/desktop screenshots and a short recording. Those captures are for product review, not evidence of deployment or a native mobile application.

## Candidate package

The candidate CI job builds a wheel, SDK source distribution and full project source ZIP from the checked-out commit after the test jobs pass. It checks package metadata, archive paths and expected files and includes SHA256SUMS. Checksums verify file integrity, not publisher identity or a digital signature. CI artifacts expire after 14 days. No GitHub Release, Git tag, PyPI publication or public visibility change is automated.

## Gate before a stable release and production migration

For the physical checks and rollback rehearsal, use [device acceptance](DEVICE_ACCEPTANCE.md). Windows CI is a platform test, not an actual device acceptance result.

- [ ] CI passes for the exact final commit, including SDK/MCP, browser, Docker restart, local demo and candidate artifacts.
- [ ] Unpack the candidate on a fresh machine and follow the quick start; independently verify SHA256SUMS.
- [ ] Review all reachable Git refs/history and assets for credentials, private addresses, identities and internal information. Rotate leaked credentials before publication; make a clean separate public repository if history is unsafe.
- [ ] Obtain maintainer approval for the tokenless-access removal and legacy request migration. Back up and test upgrades on an isolated copy, not live infrastructure.
- [ ] Test install and explicit decision tokens on physical Android/iOS devices via private HTTPS. Validate supported client-specific MCP setup separately. Confirm no duplicate notification publisher.
- [ ] Confirm MIT rights for all code and assets; review attribution, security reporting and limitations.
- [ ] Review README/demo captions and set the social preview and repository topics.
- [ ] Maintainer approves the final commit and migration plan before a stable release.

Suggested topics: ai-agents, human-in-the-loop, approvals, self-hosted, mcp, tailscale, pwa, python, open-source.

## English launch copy (draft)

**Mersad — Human approval for your AI agents.**

Running several agents shouldn't mean switching between every conversation to check what needs your attention. Mersad is a small self-hosted approval inbox: agents request a decision, you review it in one place, then they check the confirmed response. Your agents do not receive the decision token. An optional Python SDK and MCP adapter keep integrations independent of a particular agent framework.

Try the disposable local demo in one command. It uses fictional requests, never runs the proposed actions, and requires no real accounts. The beta is designed for private HTTPS access through Tailscale; background push and device onboarding remain separate work.

## نص الإعلان العربي (مسودة)

**مرصاد — قرارات وكلائك تحت إشرافك.**

بدل متابعة طلبات الوكلاء في محادثات كثيرة، مرصاد يجمع طلبات المراجعة في واجهة واحدة على الهاتف والكمبيوتر. راجع الطلب، وافق أو ارفض أو اكتب ملاحظة للمراجعة. الوكيل يطلب القرار ولا يملك رمز الموافقة. المشروع مستقل وقابل للاستضافة الذاتية ويدعم Python وMCP.

جرّب الديمو المحلي بأمر واحد. كل الطلبات تجريبية، ولا تُنفذ أي عملية فعلية. هذه نسخة بيتا للواجهة الخاصة عبر Tailscale، وليست خدمة إشعارات خلفية أو منصة تنفيذ أوتوماتيكي.

## Short promo storyboard (20 seconds, draft)

- 0–4s: Mersad logo and headline — Review your AI agents in one place.
- 4–8s: Actual recorded mobile demo inbox, fictional request shown clearly.
- 8–13s: Approve, reject, write a revision request; show confirmed decisions.
- 13–17s: Show SDK + MCP + private self-hosting.
- 17–20s: Show the verified quick-start command and GitHub project name. Add the public repository link only after approval.

A polished final promotional reel is separate from the automated browser demo recording.
