"""Publish one event to a Mersad relay.

The event id is stable: publishing the same id twice returns duplicate=true
instead of creating a second event, so retrying is always safe.
"""
import argparse
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def publish(base,token,event_id,title,body,*,loopback_test=False,approval_ttl=None,agent="",severity="normal"):
    url=urlsplit(base)
    if (not url.hostname or url.username or url.password or url.query or url.fragment
            or url.path not in ("","/") or not (
                (url.scheme=="https" and url.hostname.endswith(".ts.net"))
                or (loopback_test and url.scheme=="http" and url.hostname=="127.0.0.1"))):
        raise ValueError("Use the private Tailnet HTTPS URL")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token):
        raise ValueError("Write token is missing or invalid")
    if not (isinstance(agent,str) and len(agent)<=80 and agent==agent.strip()
            and severity in ("low","normal","high","critical")):
        raise ValueError("Invalid agent or severity")
    payload={"id":event_id,"title":title,"body":body}
    if agent: payload["agent"]=agent
    if severity!="normal": payload["severity"]=severity
    if approval_ttl is not None:
        if type(approval_ttl) is not int or not 30<=approval_ttl<=1800:
            raise ValueError("Approval duration must be 30–1800 seconds")
        payload["approval_ttl"]=approval_ttl
    request=Request(base.rstrip("/")+"/v1/events",method="POST",
                    headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                    data=json.dumps(payload,ensure_ascii=False).encode())
    try:
        with build_opener(NoRedirect()).open(request,timeout=10) as response:
            return response.status,json.loads(response.read(8192))
    except HTTPError as e:
        raise RuntimeError(f"Relay rejected event (HTTP {e.code})") from None

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True)
    p.add_argument("--id",required=True)
    p.add_argument("--title",required=True)
    p.add_argument("--body",required=True)
    p.add_argument("--approval-ttl",type=int,default=None)
    p.add_argument("--agent",default="")
    p.add_argument("--severity",choices=("low","normal","high","critical"),default="normal")
    a=p.parse_args()
    code,result=publish(a.url,os.environ.get("MERSAD_WRITE_TOKEN",""),a.id,a.title,a.body,approval_ttl=a.approval_ttl,agent=a.agent,severity=a.severity)
    print(json.dumps({"status":code,"duplicate":result["duplicate"]}))
