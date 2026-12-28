import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import ProxyHandler

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"server"))
import publish
import relay

R,W,D="r"*40,"w"*40,"d"*40

class FakeOpener:
    handlers=()
    def __init__(self,*handlers):
        FakeOpener.handlers=handlers
    def open(self,request,timeout=None):
        raise URLError("offline test")

class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=relay.make_server(0,str(Path(self.tmp.name)/"publish.sqlite3"),R,W,D)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()

    def test_publish_round_trip_and_duplicate(self):
        status,result=publish.publish(self.base,W,"pub-1","Deploy?","Ship it?",loopback_test=True,approval_ttl=600)
        self.assertEqual(status,201)
        self.assertFalse(result["duplicate"])
        status,result=publish.publish(self.base,W,"pub-1","Deploy?","Ship it?",loopback_test=True,approval_ttl=600)
        self.assertTrue(result["duplicate"])

    def test_write_token_never_goes_through_environment_proxy(self):
        with patch.dict(os.environ,{"https_proxy":"http://127.0.0.1:9","HTTPS_PROXY":"http://127.0.0.1:9"}), \
                patch.object(publish,"build_opener",FakeOpener):
            with self.assertRaises(URLError):
                publish.publish("https://host.example.ts.net",W,"pub-2","Title","Body")
        self.assertTrue(any(isinstance(h,ProxyHandler) and h.proxies=={} for h in FakeOpener.handlers))

if __name__=="__main__":
    unittest.main()
