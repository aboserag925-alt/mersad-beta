#!/usr/bin/env python3
"""Seed demo agents so a fresh Mersad shows something real."""
import json, os, urllib.request
URL = os.environ.get("MERSAD_URL", "http://127.0.0.1:8874")
TOKEN = os.environ["MERSAD_WRITE_TOKEN"]
EVENTS = [
    ("demo-deploy", "Claude wants to deploy", "Ship v2 to production?", 1800),
    ("demo-delete", "ChatGPT wants to delete files", "Remove 12 old build artifacts?", 1800),
    ("demo-done", "Hermes finished", "Nightly report is ready.", None),
]
for eid, title, body, ttl in EVENTS:
    payload = {"id": eid, "title": title, "body": body}
    if ttl: payload["approval_ttl"] = ttl
    req = urllib.request.Request(URL + "/v1/events", method="POST",
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
        data=json.dumps(payload).encode())
    print(eid, urllib.request.urlopen(req, timeout=10).status)
