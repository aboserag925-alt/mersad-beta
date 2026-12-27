from contextlib import closing
import concurrent.futures
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import relay

READ, WRITE, DECIDE = "r"*40, "w"*40, "d"*40

class RelayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = relay.make_server(0, str(Path(self.tmp.name)/"test.sqlite3"), READ, WRITE, DECIDE)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def call(self, method, path, token=None, payload=None, headers=None):
        h = {"Content-Type":"application/json", **(headers or {})}
        if token is not None: h["Authorization"] = "Bearer "+token
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}"+path, method=method,
            headers=h, data=json.dumps(payload).encode() if payload is not None else None)
        try:
            response = urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as err:
            response = err
        with response:
            return response.status, json.loads(response.read())

    def event(self, id="e1", approval=True):
        e = {"id":id,"title":"Deploy?","body":"Ship it?"}
        if approval: e["approval_ttl"]=600
        return self.call("POST","/v1/events",WRITE,e)

    def pending(self):
        status,page = self.call("GET","/v1/pending",READ)
        self.assertEqual(status,200)
        return page

    def decision(self, choice="approve"):
        page=self.pending(); ev=page["events"][0]
        return {"id":ev["id"],"stream":page["stream"],"revision":ev["approval"]["revision"],"choice":choice,"note":""}

    def test_decision_flow(self):
        self.assertEqual(self.event()[0],201)
        payload=self.decision()
        self.assertEqual(self.call("POST","/v1/decisions",DECIDE,payload)[0],201)
        self.assertEqual(self.pending()["events"],[])
        self.assertEqual(self.call("GET","/v1/decisions",READ)[1]["decisions"][0]["choice"],"approve")

    def test_pending_card_metadata_and_validation(self):
        payload={"id":"meta1","title":"Delete database?","body":"Drop it?",
                 "approval_ttl":600,"agent":"Mario","severity":"critical"}
        self.assertEqual(self.call("POST","/v1/events",WRITE,payload)[0],201)
        ev=self.pending()["events"][0]
        self.assertEqual(ev["agent"],"Mario")
        self.assertEqual(ev["severity"],"critical")
        self.assertGreater(ev["created_at"],0)
        self.assertLess(ev["created_at"],ev["approval"]["expires"])
        for bad in ({"severity":"urgent"},{"agent":" x"},{"agent":"x"*81}):
            self.assertEqual(self.call("POST","/v1/events",WRITE,
                {"id":"bad"+str(len(str(bad))),"title":"T","body":"B","approval_ttl":600,**bad})[0],400)

    def test_recent_decisions_latest_first_beyond_one_page(self):
        import sqlite3, time
        with closing(sqlite3.connect(str(Path(self.tmp.name)/"test.sqlite3"))) as db, db:
            for i in range(60):
                db.execute("INSERT INTO events(id,title,body) VALUES(?,?,?)",(f"h{i}",f"T{i}","B"))
                db.execute("INSERT INTO approvals VALUES(?,?,?)",(f"h{i}","a"*32,int(time.time())+600))
                db.execute("INSERT INTO decisions(event_id,choice,note,decided_at) VALUES(?,?,?,?)",
                           (f"h{i}","approve","",int(time.time())))
        status,feed=self.call("GET","/v1/decisions?recent=50",READ)
        self.assertEqual(status,200)
        self.assertEqual(len(feed["decisions"]),50)
        self.assertEqual(feed["decisions"][0]["event_id"],"h59")
        self.assertEqual(feed["decisions"][-1]["event_id"],"h10")
        self.assertEqual(self.call("GET","/v1/decisions?recent=0",READ)[0],400)

    def test_panel_wrong_token_and_danger_confirm_strings(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/decision-panel.js") as response:
            source=response.read().decode()
        self.assertIn("الرمز غير صحيح",source)
        self.assertIn('err.status===401?"badToken"',source)
        self.assertIn("confirmDanger",source)
        self.assertIn('["high","critical"].includes(ev.severity)',source)
        self.assertIn("/v1/decisions?recent=50",source)

    def test_tailnet_header_never_authenticates(self):
        h={"Tailscale-User-Login":"example.invalid"}
        for method,path in (("GET","/v1/events"),("GET","/v1/pending"),("GET","/v1/decisions"),("POST","/v1/events"),("POST","/v1/decisions")):
            with self.subTest(path=path):
                self.assertEqual(self.call(method,path,headers=h)[0],401)

    def test_roles_isolated_even_with_tailnet_header(self):
        h={"Tailscale-User-Login":"example.invalid"}
        for token in (WRITE,DECIDE):
            for path in ("/v1/events","/v1/pending","/v1/decisions"):
                self.assertEqual(self.call("GET",path,token,headers=h)[0],401)
        for token in (READ,DECIDE):
            self.assertEqual(self.call("POST","/v1/events",token,headers=h)[0],401)
        for token in (READ,WRITE):
            self.assertEqual(self.call("POST","/v1/decisions",token,headers=h)[0],401)

    def test_pending_beyond_old_events(self):
        for i in range(25): self.assertEqual(self.event("old"+str(i),False)[0],201)
        self.event("late")
        self.assertEqual([e["id"] for e in self.pending()["events"]],["late"])

    def test_pending_pagination(self):
        for i in range(53): self.event("e"+str(i))
        first=self.pending()
        self.assertEqual(len(first["events"]),50)
        status,second=self.call("GET","/v1/pending?after="+str(first["next_after"]),READ)
        self.assertEqual(status,200)
        self.assertEqual(len(second["events"]),3)
        self.assertIsNone(second["next_after"])
        self.assertEqual(len({e["id"] for e in first["events"]+second["events"]}),53)

    def test_invalid_cursors(self):
        for cursor in ("-1","bad",str(2**63)):
            self.assertEqual(self.call("GET","/v1/pending?after="+cursor,READ)[0],400)

    def test_duplicate_and_conflicting_decisions(self):
        self.event(); payload=self.decision()
        self.assertEqual(self.call("POST","/v1/decisions",DECIDE,payload)[0],201)
        self.assertTrue(self.call("POST","/v1/decisions",DECIDE,payload)[1]["duplicate"])
        self.assertEqual(self.call("POST","/v1/decisions",DECIDE,{**payload,"choice":"reject"})[0],409)

    def test_stale_revision_and_stream(self):
        self.event(); payload=self.decision()
        for field in ("revision","stream"):
            self.assertEqual(self.call("POST","/v1/decisions",DECIDE,{**payload,field:"0"*32})[0],409)
        self.assertEqual(len(self.pending()["events"]),1)

    def test_expired_approval(self):
        import sqlite3
        self.event(); payload=self.decision()
        with closing(sqlite3.connect(str(Path(self.tmp.name)/"test.sqlite3"))) as db, db:
            db.execute("UPDATE approvals SET expires=0")
        self.assertEqual(self.pending()["events"],[])
        self.assertEqual(self.call("POST","/v1/decisions",DECIDE,payload)[0],410)

    def test_concurrent_first_decision_wins(self):
        self.event(); payload=self.decision()
        def submit(choice):
            return self.call("POST","/v1/decisions",DECIDE,{**payload,"choice":choice})[0]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(submit,["approve","reject"])),[201,409])

    def test_event_idempotency(self):
        self.assertEqual(self.event()[0],201)
        self.assertTrue(self.event()[1]["duplicate"])
        self.assertEqual(len(self.pending()["events"]),1)

    def test_pwa_manifest_and_icons(self):
        import struct
        base=f"http://127.0.0.1:{self.port}"
        with urllib.request.urlopen(base+"/manifest.webmanifest") as response:
            self.assertIn("application/manifest+json",response.headers["Content-Type"])
            self.assertEqual(response.headers["Cache-Control"],"no-store")
            manifest=json.load(response)
        self.assertEqual(manifest["start_url"],"/decisions")
        self.assertEqual(manifest["display"],"standalone")
        for icon in manifest["icons"]:
            with urllib.request.urlopen(base+icon["src"]) as response:
                data=response.read()
                self.assertEqual(response.headers["Content-Type"],"image/png")
                self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
                w,h=struct.unpack(">II",data[16:24])
                self.assertEqual(icon["sizes"],f"{w}x{h}")
        with urllib.request.urlopen(base+"/sw.js") as response:
            source=response.read().decode()
            self.assertEqual(response.headers["Cache-Control"],"no-store")
            self.assertIn('req.mode !== "navigate"',source)
            self.assertNotIn("caches.open",source)
            self.assertNotIn("indexedDB",source)

    def test_pwa_disabled_without_decision_role(self):
        server=relay.make_server(0,str(Path(self.tmp.name)/"read-only.sqlite3"),READ,WRITE)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            for path in ("/decisions","/manifest.webmanifest","/sw.js","/icon-192.png","/v1/pending"):
                with self.assertRaises(urllib.error.HTTPError) as result:
                    urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}"+path)
                self.assertEqual(result.exception.code,404)
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_static_page_and_csp(self):
        for path in ("/decisions","/decisions.css","/decision-panel.js","/manifest.webmanifest","/sw.js"):
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}"+path) as response:
                self.assertEqual(response.status,200)
                self.assertIn("style-src 'self'",response.headers["Content-Security-Policy"])
                self.assertEqual(response.headers["Cache-Control"],"no-store")

if __name__=="__main__":
    unittest.main()
