#!/usr/bin/env python3
"""Disposable local demo. Never contacts a real agent or uses production credentials."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import secrets
import signal
import tempfile
import threading
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

from server.relay import make_server

EVENTS = (
    ("demo-report", "DEMO · Review a daily report", "Sample report is ready. Approve this simulated review."),
    ("demo-deploy", "DEMO · Review a release", "This is a fictional release request. Nothing will be deployed."),
    ("demo-revise", "DEMO · Review a draft", "Send a written revision request. No command will run."),
)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def call(base, path, token, payload=None):
    request=Request(base+path,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                    method="GET" if payload is None else "POST",
                    data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode())
    with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=5) as response:
        return response.status,json.load(response)

@contextmanager
def running_demo():
    # Random ephemeral credentials; do not inherit MERSAD_* settings.
    with tempfile.TemporaryDirectory(prefix="mersad-demo-") as directory:
        read,write,decide=(secrets.token_hex(24) for _ in range(3))
        server=make_server(0,str(Path(directory)/"demo.sqlite3"),read,write,decide)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        base=f"http://127.0.0.1:{server.server_address[1]}"
        try:
            for eid,title,body in EVENTS:
                status,_=call(base,"/v1/events",write,{"id":eid,"title":title,"body":body,"approval_ttl":1800})
                if status!=201:
                    raise RuntimeError("Could not seed demo")
            yield {"base_url":base,"url":base+"/decisions","read_token":read,"decision_token":decide}
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

def verify_demo(info):
    base,reader,decider=info["base_url"],info["read_token"],info["decision_token"]
    _,page=call(base,"/v1/pending",reader)
    if len(page["events"])!=3:
        raise RuntimeError("Expected three simulated requests")
    results={}
    for e,choice,note in zip(page["events"],("approve","reject","command"),("","","Please revise the sample draft.")):
        status,_=call(base,"/v1/decisions",decider,{"id":e["id"],"stream":page["stream"],
            "revision":e["approval"]["revision"],"choice":choice,"note":note})
        if status!=201:
            raise RuntimeError("Demo decision was not recorded")
        _,result=call(base,"/v1/events/status?id="+e["id"],reader)
        results[e["id"]]=result["state"]
    expected={"demo-report":"approved","demo-deploy":"rejected","demo-revise":"command_requested"}
    if results!=expected or call(base,"/v1/pending",reader)[1]["events"]:
        raise RuntimeError("Unexpected demo state")
    print("PASS: disposable demo, approve/reject/command, no external actions")

def main():
    parser=argparse.ArgumentParser(description="Isolated local Mersad demo (fictional requests)")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--self-test",action="store_true",help="Verify the three sample outcomes, then exit")
    mode.add_argument("--json",action="store_true",help="Local automated demo fixture; returns ephemeral browser credentials to stdout")
    args=parser.parse_args()
    # Clean up the temporary fixture when terminated by a local automation.
    def terminate(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,terminate)
    try:
        with running_demo() as info:
            if args.self_test:
                verify_demo(info)
                return
            if args.json:
                print(json.dumps(info),flush=True)
            else:
                print("\nMersad — LOCAL DEMO / مرصاد — تجربة محلية فقط")
                print("Open:",info["url"])
                print("Demo read token:",info["read_token"])
                print("Demo decision token:",info["decision_token"])
                print("Fictional requests. No real actions, no notification services.")
                print("Press Ctrl+C to stop and delete the demo database.\n",flush=True)
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass

if __name__=="__main__":
    main()
