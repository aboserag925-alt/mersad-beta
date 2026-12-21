from contextlib import closing
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"server"))
import relay
from mersad_sdk import Client, Receipt, RelayError, UncertainDelivery, digest_request

R,W,D="r"*40,"w"*40,"d"*40

class SDKTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=str(Path(self.tmp.name)/"relay.sqlite3")
        self.server=relay.make_server(0,self.db,R,W,D)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_address[1]}"
        self.client=Client(self.url,R,W,allow_loopback=True)

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()

    def request(self,id="task-1",body="Payload version 1",ttl=600):
        return self.client.request_approval(id,"Review task",body,ttl=ttl)

    def decide(self,handle,choice,note=""):
        status=self.client.status(handle)
        req=urllib.request.Request(self.url+"/v1/decisions",headers={"Authorization":"Bearer "+D,"Content-Type":"application/json"},
            data=json.dumps({"id":handle.event_id,"stream":handle.stream,"revision":status["revision"],"choice":choice,"note":note}).encode())
        with urllib.request.urlopen(req,timeout=3) as response:
            self.assertEqual(response.status,201)

    def test_exact_request_and_approval(self):
        h=self.request()
        self.assertEqual(h.request_digest,digest_request("task-1","Review task","Payload version 1",600))
        self.assertEqual(self.client.status(h)["state"],"pending")
        self.decide(h,"approve")
        self.assertEqual(self.client.status(h)["state"],"approved")

    def test_reject_and_command_are_not_approval(self):
        for i,choice,state,note in [(1,"reject","rejected",""),(2,"command","command_requested","revise plan")]:
            h=self.request(f"task-{i}");self.decide(h,choice,note)
            status=self.client.status(h)
            self.assertEqual(status["state"],state);self.assertEqual(status["decision"]["note"],note)

    def test_exact_idempotent_retry(self):
        first=self.request();second=self.request()
        self.assertEqual(first,second);self.assertTrue(second.duplicate)

    def test_changed_body_or_ttl_rejected_even_after_approval(self):
        h=self.request();self.decide(h,"approve")
        for body,ttl in [("Changed",600),("Payload version 1",900)]:
            with self.assertRaises(RelayError) as e:self.request(body=body,ttl=ttl)
            self.assertEqual(e.exception.code,"id_conflict")
        self.assertEqual(self.client.status(h)["state"],"approved")

    def test_reused_notification_id_cannot_become_approval(self):
        self.client.notify("notice","Review task","Payload version 1")
        with self.assertRaises(RelayError) as e:self.request("notice")
        self.assertEqual(e.exception.code,"id_conflict")

    def test_changed_digest_and_stream_rejected(self):
        h=self.request();self.decide(h,"approve")
        for bad in (Receipt(h.event_id,h.stream,"0"*64),Receipt(h.event_id,"0"*32,h.request_digest)):
            with self.assertRaises(RelayError) as e:self.client.status(bad)
            self.assertEqual(e.exception.code,"unverified_receipt")

    def test_stream_precondition_prevents_write(self):
        with self.assertRaises(RelayError) as e:
            self.client._call("/v1/events",payload={"id":"wrong-stream","title":"Review","body":"Task","approval_ttl":600,"expected_stream":"0"*32})
        self.assertEqual(e.exception.code,"stream_changed")
        with closing(sqlite3.connect(self.db)) as c, c:self.assertEqual(c.execute("SELECT count(*) FROM events").fetchone()[0],0)

    def test_lost_write_response_recover_without_resend(self):
        call=self.client._call
        def lost(path,*,payload=None):
            result=call(path,payload=payload)
            if payload is not None:raise OSError("connection lost after commit")
            return result
        with patch.object(self.client,"_call",side_effect=lost) as mocked:
            with self.assertRaises(UncertainDelivery) as e:self.request()
            self.assertEqual(mocked.call_count,2)
        self.assertEqual(self.client.status(e.exception.receipt)["state"],"pending")
        with closing(sqlite3.connect(self.db)) as c, c:self.assertEqual(c.execute("SELECT count(*) FROM events").fetchone()[0],1)

    def test_expiry_and_notification(self):
        h=self.request()
        with closing(sqlite3.connect(self.db)) as c, c:c.execute("UPDATE approvals SET expires=0")
        self.assertEqual(self.client.status(h)["state"],"expired")
        self.assertEqual(self.client.status(self.client.notify("n","Notice","Info"))["state"],"notification")

    def test_legacy_unverified(self):
        with closing(sqlite3.connect(self.db)) as c, c:c.execute("INSERT INTO events(id,title,body) VALUES(?,?,?)",("legacy","Review task","Payload version 1"))
        with self.assertRaises(RelayError) as e:self.request("legacy")
        self.assertEqual(e.exception.code,"legacy_unverified")
        data=self.client._call("/v1/events/status?id=legacy")
        self.assertEqual(data["state"],"unverified_legacy")
        self.assertIsNone(data["request_digest"])

    def test_status_role_protected(self):
        self.request()
        for token in (W,D,None):
            req=urllib.request.Request(self.url+"/v1/events/status?id=task-1",headers={"Authorization":"Bearer "+token} if token else {})
            with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
            self.assertEqual(e.exception.code,401);e.exception.close()

    def test_client_refuses_untrusted_url_and_same_token(self):
        for url in ("https://example.org","http://outside.ts.net","https://user@outside.ts.net","https://outside.ts.net/path","https://outside.ts.net?x=1"):
            with self.assertRaises(ValueError):Client(url,R,W)
        with self.assertRaises(ValueError):Client(self.url,R,W)
        with self.assertRaises(ValueError):Client(self.url,R,R,allow_loopback=True)
        with self.assertRaises(ValueError):self.client.request_approval("a","t","b",ttl=None)

if __name__=="__main__":
    unittest.main()
