"""Mersad relay: events, approvals and decisions, bound to loopback only.

Publish it to your own devices with `tailscale serve`; see SECURITY.md.
"""
import argparse
import hmac
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

MAX_EVENTS = 20000
VALID_ID = re.compile(r"[A-Za-z0-9._:-]{1,160}", re.ASCII)
VALID_TOKEN = re.compile(r"[a-zA-Z0-9_-]{32,128}", re.ASCII)

SEVERITIES = ("low", "normal", "high", "critical")

def request_digest(event_id, title, body, ttl, agent="", severity="normal"):
    parts=[event_id,title,body,ttl]
    if agent or severity != "normal":
        parts += [agent, severity]
    encoded=json.dumps(parts,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def make_server(port, db_path, reader, writer, decider=None, *, bind="127.0.0.1"):
    if not all(VALID_TOKEN.fullmatch(t) for t in (reader, writer)) or hmac.compare_digest(reader, writer):
        raise ValueError("Set two distinct tokens of at least 32 URL-safe characters")
    if decider is not None and (not VALID_TOKEN.fullmatch(decider) or decider in (reader, writer)):
        raise ValueError("Decision token must be distinct")
    def db():
        conn=sqlite3.connect(db_path, timeout=5, isolation_level=None)
        conn.row_factory=sqlite3.Row
        return conn
    with closing(db()) as conn:
        conn.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,
          id TEXT NOT NULL UNIQUE, title TEXT NOT NULL, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS approvals(event_id TEXT PRIMARY KEY REFERENCES events(id),
          revision TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS decisions(seq INTEGER PRIMARY KEY AUTOINCREMENT,
          event_id TEXT NOT NULL UNIQUE REFERENCES approvals(event_id),
          choice TEXT NOT NULL, note TEXT NOT NULL, decided_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS event_requests(event_id TEXT PRIMARY KEY REFERENCES events(id),
          digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);""")
        columns={row[1] for row in conn.execute("PRAGMA table_info(events)")}
        for name, definition in (("agent","TEXT NOT NULL DEFAULT ''"),
                                 ("severity","TEXT NOT NULL DEFAULT 'normal'"),
                                 ("created_at","INTEGER NOT NULL DEFAULT 0")):
            if name not in columns:
                conn.execute(f"ALTER TABLE events ADD COLUMN {name} {definition}")
        conn.execute("INSERT OR IGNORE INTO meta VALUES('stream',?)",(uuid4().hex,))
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(10)
            super().setup()
        def log_message(self,*_):
            pass # never log tokens or contents
        def reply(self, status, data):
            buf=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
            self.send_response(status)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(buf)))
            self.end_headers()
            self.wfile.write(buf)
        def auth(self, secret):
            # Tailnet identity is not an application role. Always require the role token.
            val=self.headers.get("Authorization","")
            return hmac.compare_digest(val.encode(),("Bearer "+secret).encode())
        def do_GET(self):
            target=urlsplit(self.path)
            assets = {
                "/decisions": ("decisions.html", "text/html"),
                "/decision-panel.js": ("decision-panel.js", "application/javascript"),
                "/decisions.css": ("decisions.css", "text/css"),
                "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
                "/sw.js": ("sw.js", "application/javascript"),
                "/icon-192.png": ("icon-192.png", "image/png"),
                "/icon-512.png": ("icon-512.png", "image/png"),
            }
            if target.path in assets:
                if not decider:
                    return self.reply(404,{"error":"not_found"})
                name, content_type = assets[target.path]
                data = (Path(__file__).parent/"web"/name).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type",content_type + ("; charset=utf-8" if content_type.startswith("text/") or content_type.startswith("application/") else ""))
                self.send_header("Cache-Control","no-store")
                self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; manifest-src 'self'; worker-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
                self.send_header("Referrer-Policy","no-referrer")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Content-Length",str(len(data)))
                self.end_headers()
                return self.wfile.write(data)
            if target.path == "/v1/decisions":
                return self.decision_feed(target)
            if target.path == "/v1/pending":
                return self.pending_feed(target)
            if target.path == "/v1/events/status":
                return self.event_status(target)
            if target.path!="/v1/events":
                return self.reply(404,{"error":"not_found"})
            if not self.auth(reader):
                return self.reply(401,{"error":"unauthorized"})
            try:
                after=int(parse_qs(target.query).get("after",["-1"])[0])
                if after < -1 or after > 2**63-1:
                    raise ValueError()
            except ValueError:
                return self.reply(400,{"error":"bad_cursor"})
            try:
                with closing(db()) as c:
                    c.execute("BEGIN")
                    stream=c.execute("SELECT value FROM meta WHERE key='stream'").fetchone()[0]
                    head=c.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]
                    items=[] if after==-1 else [dict(row) for row in c.execute(
                        "SELECT seq,id,title,body,agent,severity,created_at FROM events WHERE seq>? ORDER BY seq LIMIT 20",(after,))]
                    if decider:
                        for event in items:
                            row=c.execute("""SELECT revision,expires FROM approvals a
                                WHERE a.event_id=? AND expires>? AND NOT EXISTS
                                (SELECT 1 FROM decisions d WHERE d.event_id=a.event_id)""",
                                (event["id"],int(time.time()))).fetchone()
                            if row:
                                event["approval"]=dict(row)
                    self.reply(200,{"stream":stream,"head":head,"events":items})
            except sqlite3.Error:
                self.reply(503,{"error":"unavailable"})
        def event_status(self, target):
            if not self.auth(reader):
                return self.reply(401, {"error": "unauthorized"})
            ids = parse_qs(target.query).get("id", [])
            if len(ids) != 1 or not VALID_ID.fullmatch(ids[0]):
                return self.reply(400, {"error": "bad_id"})
            try:
                with closing(db()) as c:
                    c.execute("BEGIN")
                    stream=c.execute("SELECT value FROM meta WHERE key='stream'").fetchone()[0]
                    row=c.execute("""SELECT e.id,e.seq,r.digest,a.revision,a.expires,
                        d.choice,d.note,d.decided_at FROM events e
                        LEFT JOIN event_requests r ON r.event_id=e.id
                        LEFT JOIN approvals a ON a.event_id=e.id
                        LEFT JOIN decisions d ON d.event_id=e.id WHERE e.id=?""",(ids[0],)).fetchone()
                    if not row:
                        return self.reply(404, {"error": "not_found", "stream": stream})
                    state="unverified_legacy"
                    if row["digest"]:
                        if row["choice"]:
                            state={"approve":"approved","reject":"rejected","command":"command_requested"}[row["choice"]]
                        elif not row["revision"]:
                            state="notification"
                        else:
                            state="pending" if row["expires"]>int(time.time()) else "expired"
                    decision={"choice":row["choice"],"note":row["note"],"decided_at":row["decided_at"]} if row["choice"] and row["digest"] else None
                    return self.reply(200,{"id":row["id"],"seq":row["seq"],"stream":stream,
                        "request_digest":row["digest"],"state":state,"revision":row["revision"],
                        "expires":row["expires"],"decision":decision})
            except sqlite3.Error:
                return self.reply(503,{"error":"unavailable"})

        def pending_feed(self, target):
            if not decider:
                return self.reply(404, {"error": "not_found"})
            if not self.auth(reader):
                return self.reply(401, {"error": "unauthorized"})
            try:
                after = int(parse_qs(target.query).get("after", ["0"])[0])
                if not 0 <= after <= 2**63-1:
                    raise ValueError()
            except ValueError:
                return self.reply(400, {"error": "bad_cursor"})
            try:
                with closing(db()) as c:
                    c.execute("BEGIN")
                    stream = c.execute("SELECT value FROM meta WHERE key='stream'").fetchone()[0]
                    rows = c.execute("""SELECT e.seq,e.id,e.title,e.body,e.agent,e.severity,
                        e.created_at,a.revision,a.expires
                        FROM events e JOIN approvals a ON a.event_id=e.id
                        WHERE e.seq>? AND a.expires>? AND NOT EXISTS
                        (SELECT 1 FROM decisions d WHERE d.event_id=e.id)
                        ORDER BY e.seq LIMIT 51""", (after, int(time.time()))).fetchall()
                    events = [{"seq": r["seq"], "id": r["id"], "title": r["title"],
                        "body": r["body"], "agent": r["agent"], "severity": r["severity"],
                        "created_at": r["created_at"],
                        "approval": {"revision": r["revision"],
                        "expires": r["expires"]}} for r in rows[:50]]
                    return self.reply(200, {"stream": stream, "events": events,
                        "next_after": events[-1]["seq"] if len(rows)>50 else None})
            except sqlite3.Error:
                return self.reply(503, {"error": "unavailable"})

        def decision_feed(self, target):
            if not decider:
                return self.reply(404,{"error":"not_found"})
            if not self.auth(reader):
                return self.reply(401,{"error":"unauthorized"})
            query=parse_qs(target.query)
            try:
                after=int(query.get("after",["0"])[0])
                recent=int(query["recent"][0]) if "recent" in query else None
                if not 0 <= after <= 2**63-1 or (recent is not None and not 1 <= recent <= 100):
                    raise ValueError()
            except ValueError:
                return self.reply(400,{"error":"bad_cursor"})
            try:
                with closing(db()) as c:
                    c.execute("BEGIN")
                    stream=c.execute("SELECT value FROM meta WHERE key='stream'").fetchone()[0]
                    if recent is not None:
                        rows=[dict(r) for r in c.execute("""SELECT d.seq,d.event_id,e.title,d.choice,
                            d.note,d.decided_at FROM decisions d JOIN events e ON e.id=d.event_id
                            ORDER BY d.seq DESC LIMIT ?""",(recent,))]
                    else:
                        rows=[dict(r) for r in c.execute("""SELECT d.seq,d.event_id,e.title,d.choice,
                            d.note,d.decided_at FROM decisions d JOIN events e ON e.id=d.event_id
                            WHERE d.seq>? ORDER BY d.seq LIMIT 50""",(after,))]
                return self.reply(200,{"stream":stream,"decisions":rows})
            except sqlite3.Error:
                return self.reply(503,{"error":"unavailable"})

        def record_decision(self):
            if not decider:
                return self.reply(404,{"error":"not_found"})
            if not self.auth(decider):
                return self.reply(401,{"error":"unauthorized"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0 < size <= 8192:
                    raise ValueError()
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict) or set(data)!={"id","stream","revision","choice","note"}:
                    raise ValueError()
                i,s,r,choice,n=(data[k] for k in ("id","stream","revision","choice","note"))
                if not (all(isinstance(x,str) for x in (i,s,r,choice,n)) and VALID_ID.fullmatch(i)
                        and re.fullmatch(r"[a-f0-9]{32}",s) and re.fullmatch(r"[a-f0-9]{32}",r)
                        and choice in ("approve","reject","command")
                        and ((choice=="command" and n==n.strip() and 1<=len(n)<=500) or
                             (choice!="command" and not n))):
                    raise ValueError()
                n.encode("utf-8")
            except (ValueError,UnicodeError):
                return self.reply(400,{"error":"bad_decision"})
            try:
                with closing(db()) as c:
                    c.execute("BEGIN IMMEDIATE")
                    current=c.execute("SELECT value FROM meta WHERE key='stream'").fetchone()[0]
                    approval=c.execute("SELECT revision,expires FROM approvals WHERE event_id=?",(i,)).fetchone()
                    if current!=s or not approval or approval["revision"]!=r:
                        return self.reply(409,{"error":"stale"})
                    old=c.execute("SELECT seq,choice,note FROM decisions WHERE event_id=?",(i,)).fetchone()
                    if old:
                        if (old["choice"],old["note"])!=(choice,n):
                            return self.reply(409,{"error":"already_decided"})
                        return self.reply(200,{"id":i,"seq":old["seq"],"duplicate":True})
                    now=int(time.time())
                    if approval["expires"]<=now:
                        return self.reply(410,{"error":"expired"})
                    seq=c.execute("INSERT INTO decisions(event_id,choice,note,decided_at) VALUES(?,?,?,?)",
                                  (i,choice,n,now)).lastrowid
                    c.commit()
                return self.reply(201,{"id":i,"seq":seq,"duplicate":False})
            except sqlite3.Error:
                return self.reply(503,{"error":"unavailable"})

        def do_POST(self):
            if self.path == "/v1/decisions":
                return self.record_decision()
            if self.path!="/v1/events":
                return self.reply(404,{"error":"not_found"})
            if not self.auth(writer):
                return self.reply(401,{"error":"unauthorized"})
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=8192:
                    raise ValueError()
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError()
                i,t,b=(data.get(k) for k in ("id","title","body"))
                if not (isinstance(i,str) and VALID_ID.fullmatch(i) and
                    isinstance(t,str) and 0<len(t.strip())<=100 and len(t)<=100 and
                    isinstance(b,str) and 0<len(b.strip())<=500 and len(b)<=500):
                    raise ValueError()
                (t+b).encode("utf-8") # reject unpaired surrogates
                expected_stream=data.get("expected_stream")
                if "expected_stream" in data and (not isinstance(expected_stream,str) or not re.fullmatch(r"[a-f0-9]{32}",expected_stream)):
                    raise ValueError()
                ttl=data.get("approval_ttl")
                if "approval_ttl" in data and (not decider or type(ttl) is not int or not 30<=ttl<=1800):
                    raise ValueError()
                agent=data.get("agent","")
                severity=data.get("severity","normal")
                if not (isinstance(agent,str) and len(agent)<=80 and agent==agent.strip()
                        and severity in SEVERITIES):
                    raise ValueError()
                agent.encode("utf-8")
            except (ValueError,UnicodeError):
                return self.reply(400,{"error":"bad_event"})
            try:
                with closing(db()) as c:
                    c.execute("BEGIN IMMEDIATE")
                    stream=c.execute("SELECT value FROM meta WHERE key='stream'").fetchone()[0]
                    if expected_stream is not None and expected_stream!=stream:
                        return self.reply(409,{"error":"stream_changed"})
                    digest=request_digest(i,t,b,ttl,agent,severity)
                    old=c.execute("""SELECT e.seq,r.digest FROM events e
                        LEFT JOIN event_requests r ON r.event_id=e.id WHERE e.id=?""",(i,)).fetchone()
                    if old:
                        if not old["digest"]:
                            return self.reply(409,{"error":"legacy_unverified"})
                        if not hmac.compare_digest(old["digest"],digest):
                            return self.reply(409,{"error":"id_conflict"})
                        c.commit()
                        return self.reply(200,{"id":i,"seq":old["seq"],"duplicate":True,"stream":stream,"request_digest":digest})
                    if c.execute("SELECT count(*) FROM events").fetchone()[0]>=MAX_EVENTS:
                        c.rollback()
                        return self.reply(507,{"error":"event_store_full"})
                    seq=c.execute("INSERT INTO events(id,title,body,agent,severity,created_at) VALUES(?,?,?,?,?,?)",
                                  (i,t,b,agent,severity,int(time.time()))).lastrowid
                    c.execute("INSERT INTO event_requests VALUES(?,?)",(i,digest))
                    if ttl is not None:
                        c.execute("INSERT INTO approvals(event_id,revision,expires) VALUES(?,?,?)",
                                  (i,uuid4().hex,int(time.time())+ttl))
                    c.commit()
                    self.reply(201,{"id":i,"seq":seq,"duplicate":False,"stream":stream,"request_digest":digest})
            except sqlite3.Error:
                self.reply(503,{"error":"unavailable"})
    server=ThreadingHTTPServer((bind,port),Handler)
    server.daemon_threads=True
    return server

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("--db",default="mersad-pilot.sqlite3")
    p.add_argument("--port",type=int,default=8874)
    p.add_argument("--bind", choices=("127.0.0.1", "0.0.0.0"), default="127.0.0.1",
                   help="Use 0.0.0.0 only inside the isolated Docker container")
    a=p.parse_args()
    with make_server(a.port,a.db,os.environ.get("MERSAD_READ_TOKEN",""),os.environ.get("MERSAD_WRITE_TOKEN",""),os.environ.get("MERSAD_DECISION_TOKEN") or None, bind=a.bind) as server:
        print("Mersad relay started on " + a.bind,flush=True)
        server.serve_forever()
