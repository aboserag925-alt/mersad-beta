# Practical uses / استخدامات عملية

| Workflow | Request | Human response |
| --- | --- | --- |
| Release review / مراجعة إصدار | Review a proposed release summary and exact artifact digest | Approve or request a revision |
| Content publishing / مراجعة محتوى | Review a draft post and destination | Approve, reject or request edits |
| Operations / عمليات | Review a proposed restart and maintenance reason | Reject or approve the recorded request |

These are real integration patterns, not claims of tested production integrations. Mersad records a decision only; it never executes or deploys anything.

## Try the real protocol without touching production

Run `python demo_local.py` to interact with three fictional requests on a temporary local SQLite database. For a scripted end-to-end example, run:

```sh
python demo_local.py --self-test
```

## Connect a Python agent to your own relay

Follow the [integration guide](INTEGRATIONS.md) to install the SDK and set read/write tokens for the private HTTPS relay. Then:

```sh
python examples/agent_approval.py request review-unique-001 "Review release draft" "Inspect the artifact and deployment plan; no action will execute."
```

Open the decision inbox with the separate human decision token. Copy the receipt's event_id, stream and request_digest into the status command:

```sh
python examples/agent_approval.py status EVENT_ID STREAM REQUEST_DIGEST
```

The verified status is printed as JSON. Replace the example occurrence ID for every new operation. If submission is uncertain, keep the same receipt; never create another request just to retry. An approved status is not execution permission. The caller must enforce its own independent operation binding, freshness, and idempotency checks.
