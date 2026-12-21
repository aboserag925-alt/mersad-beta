"""Migration rehearsal on a disposable copy of a v0.2-style database."""
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"server"))
import relay
from mersad_sdk import Client, RelayError

R,W,D="r"*40,"w"*40,"d"*40

class MigrationTests(unittest.TestCase):
    def test_legacy_database_copy_migrates_without_verifying_old_approvals(self):
        with tempfile.TemporaryDirectory() as directory:
            original=Path(directory)/"legacy.sqlite3"
            copy=Path(directory)/"isolated-copy.sqlite3"
            stream="a"*32
            now=int(time.time())
            with closing(sqlite3.connect(original)) as db:
                db.executescript("""CREATE TABLE events(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    id TEXT NOT NULL UNIQUE,title TEXT NOT NULL,body TEXT NOT NULL);
                    CREATE TABLE approvals(event_id TEXT PRIMARY KEY REFERENCES events(id),
                    revision TEXT NOT NULL,expires INTEGER NOT NULL);
                    CREATE TABLE decisions(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE REFERENCES approvals(event_id),
                    choice TEXT NOT NULL,note TEXT NOT NULL,decided_at INTEGER NOT NULL);
                    CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);""")
                db.execute("INSERT INTO meta VALUES('stream',?)",(stream,))
                db.execute("INSERT INTO events(id,title,body) VALUES('old','Legacy title','Legacy body')")
                db.execute("INSERT INTO approvals VALUES('old',?,?)",("b"*32,now+600))
                db.execute("INSERT INTO decisions(event_id,choice,note,decided_at) VALUES('old','approve','',?)",(now,))
                db.commit()
                with closing(sqlite3.connect(copy)) as dst:db.backup(dst)
            before=original.read_bytes()
            server=relay.make_server(0,str(copy),R,W,D)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            base=f"http://127.0.0.1:{server.server_address[1]}"
            def read(path):
                req=urllib.request.Request(base+path,headers={"Authorization":"Bearer "+R})
                with urllib.request.urlopen(req,timeout=5) as resp:return json.load(resp)
            try:
                self.assertEqual(read("/v1/decisions")["decisions"][0]["choice"],"approve")
                status=read("/v1/events/status?id=old")
                self.assertEqual(status["stream"],stream)
                self.assertEqual(status["state"],"unverified_legacy")
                self.assertIsNone(status["decision"])
                self.assertIsNone(status["request_digest"])
                client=Client(base,R,W,allow_loopback=True)
                with self.assertRaises(RelayError) as conflict:
                    client.request_approval("old","Legacy title","Legacy body")
                self.assertEqual(conflict.exception.code,"legacy_unverified")
                receipt=client.request_approval("fresh","New review","Isolated fixture")
                self.assertEqual(client.status(receipt)["state"],"pending")
            finally:
                server.shutdown();server.server_close();worker.join()
            # The source database must not be changed by the rehearsal.
            self.assertEqual(original.read_bytes(),before)
            with closing(sqlite3.connect(original)) as db:
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='event_requests'").fetchone())
