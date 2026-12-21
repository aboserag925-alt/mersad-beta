#!/bin/sh
# CI-only fixture; never run against the user's existing deployment.
set -eu
export MERSAD_READ_TOKEN="$(printf '%040d' 1)"
export MERSAD_WRITE_TOKEN="$(printf '%040d' 2)"
export MERSAD_DECISION_TOKEN="$(printf '%040d' 3)"
export COMPOSE_PROJECT_NAME=mersad-beta-ci
trap 'docker compose down -v' EXIT
docker compose up --build -d
python - <<'PYDOCKER'
import json, os, time, urllib.request
base="http://127.0.0.1:8874"
def call(path, role, payload=None):
    data=json.dumps(payload).encode() if payload else None
    req=urllib.request.Request(base+path,data=data,headers={"Authorization":"Bearer "+os.environ["MERSAD_"+role+"_TOKEN"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=3) as r: return r.status,json.load(r)
for i in range(30):
    try:
        call("/v1/pending","READ");break
    except OSError: time.sleep(1)
else: raise RuntimeError("Container port not reachable")
assert call("/v1/events","WRITE",{"id":"docker-smoke","title":"Test","body":"Fixture only","approval_ttl":600})[0]==201
_,page=call("/v1/pending","READ")
e=page["events"][0]
assert call("/v1/decisions","DECISION",{"id":e["id"],"stream":page["stream"],"revision":e["approval"]["revision"],"choice":"approve","note":""})[0]==201
print("PASS: host loopback -> container -> SQLite -> decision")
PYDOCKER
docker compose restart
python - <<'PYDOCKER'
import json,os,time,urllib.request
req=urllib.request.Request("http://127.0.0.1:8874/v1/decisions",headers={"Authorization":"Bearer "+os.environ["MERSAD_READ_TOKEN"]})
for i in range(30):
    try:
        with urllib.request.urlopen(req,timeout=3) as r: page=json.load(r)
        break
    except OSError: time.sleep(1)
else: raise RuntimeError("Container did not recover")
assert page["decisions"][0]["event_id"]=="docker-smoke"
assert page["decisions"][0]["choice"]=="approve"
print("PASS: confirmed decision survives restart")
PYDOCKER
