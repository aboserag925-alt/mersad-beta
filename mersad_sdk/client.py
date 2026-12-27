"""Dependency-free read/publish client. Never auto-retries a write."""
import hashlib
import hmac
from http.client import HTTPException
import json
import re
from dataclasses import dataclass, asdict, field
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

ID = re.compile(r"[A-Za-z0-9._:-]{1,160}", re.ASCII)
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}", re.ASCII)
STREAM = re.compile(r"[a-f0-9]{32}", re.ASCII)
DIGEST = re.compile(r"[a-f0-9]{64}", re.ASCII)
STATES = {"pending","expired","approved","rejected","command_requested","notification","unverified_legacy"}

class RelayError(RuntimeError):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(f"Relay {status}: {code}")

class UncertainDelivery(RuntimeError):
    def __init__(self, receipt):
        self.receipt=receipt
        super().__init__("Delivery unconfirmed; check status with this receipt. Do not create a replacement request.")

@dataclass(frozen=True)
class Receipt:
    event_id: str
    stream: str
    request_digest: str
    duplicate: bool = field(default=False, compare=False)
    def __post_init__(self):
        if not (isinstance(self.event_id,str) and ID.fullmatch(self.event_id)
                and isinstance(self.stream,str) and STREAM.fullmatch(self.stream)
                and isinstance(self.request_digest,str) and DIGEST.fullmatch(self.request_digest)):
            raise ValueError("Invalid receipt")
    def as_dict(self):
        return asdict(self)

SEVERITIES = {"low","normal","high","critical"}

def digest_request(event_id,title,body,approval_ttl,agent="",severity="normal"):
    parts=[event_id,title,body,approval_ttl]
    if agent or severity != "normal":
        parts += [agent,severity]
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

class Client:
    def __init__(self,base_url,read_token,write_token,*,allow_loopback=False,timeout=10):
        u=urlsplit(base_url)
        if (not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("","/")
                or not ((u.scheme=="https" and u.hostname.endswith(".ts.net"))
                or (allow_loopback and u.scheme=="http" and u.hostname=="127.0.0.1"))):
            raise ValueError("Use a private Tailnet HTTPS URL (HTTP loopback only for local fixtures)")
        if not all(isinstance(t,str) and TOKEN.fullmatch(t) for t in (read_token,write_token)) or hmac.compare_digest(read_token,write_token):
            raise ValueError("Distinct read/write tokens required")
        if not isinstance(timeout,(int,float)) or not 0<timeout<=30:
            raise ValueError("Timeout must be >0 and <=30 seconds")
        self.base=base_url.rstrip("/")
        self._read=read_token
        self._write=write_token
        self._timeout=timeout
        # Never follow redirects or use environment proxies carrying bearer credentials.
        self._opener=build_opener(ProxyHandler({}),_NoRedirect())

    def _call(self,path,*,payload=None):
        token=self._read if payload is None else self._write
        req=Request(self.base+path,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
                    method="GET" if payload is None else "POST",
                    data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode("utf-8"))
        try:
            with self._opener.open(req,timeout=self._timeout) as res:
                data=json.loads(res.read(65536))
                if not isinstance(data,dict):
                    raise ValueError("Malformed relay response")
                return data
        except HTTPError as err:
            code="request_failed"
            try:
                parsed=json.loads(err.read(8192))
                candidate=parsed.get("error")
                if isinstance(candidate,str) and re.fullmatch(r"[a-z_]{1,50}",candidate):
                    code=candidate
            except (ValueError,AttributeError,OSError):
                pass
            finally:
                err.close()
            raise RelayError(err.code,code) from None
        except (HTTPException,URLError,OSError) as err:
            raise OSError("Relay transport unavailable") from None

    def _publish(self,event_id,title,body,ttl,agent="",severity="normal"):
        if not (isinstance(event_id,str) and ID.fullmatch(event_id) and isinstance(title,str) and 0<len(title.strip())<=100 and len(title)<=100
                and isinstance(body,str) and 0<len(body.strip())<=500 and len(body)<=500
                and isinstance(agent,str) and len(agent)<=80 and agent==agent.strip()
                and severity in SEVERITIES):
            raise ValueError("Invalid event id, title, body, agent or severity")
        if ttl is not None and (type(ttl) is not int or not 30<=ttl<=1800):
            raise ValueError("Approval TTL must be 30–1800 seconds")
        digest=digest_request(event_id,title,body,ttl,agent,severity)
        stream=self._call("/v1/events?after=-1").get("stream")
        receipt=Receipt(event_id,stream,digest)
        payload={"id":event_id,"title":title,"body":body,"expected_stream":stream}
        if agent:
            payload["agent"]=agent
        if severity != "normal":
            payload["severity"]=severity
        if ttl is not None:
            payload["approval_ttl"]=ttl
        try:
            response=self._call("/v1/events",payload=payload)
            if (response.get("id")!=event_id or response.get("stream")!=stream or response.get("request_digest")!=digest
                    or not isinstance(response.get("duplicate"),bool)):
                raise ValueError("Unconfirmed relay response")
        except RelayError as err:
            if 400<=err.status<500:
                raise
            raise UncertainDelivery(receipt) from None
        except (URLError,OSError,ValueError):
            raise UncertainDelivery(receipt) from None
        return Receipt(event_id,stream,digest,response["duplicate"])

    def request_approval(self,event_id,title,body,*,ttl=600,agent="",severity="normal"):
        """Request human review only. Never executes or interprets the action."""
        if type(ttl) is not int or not 30<=ttl<=1800:
            raise ValueError("Approval TTL must be 30–1800 seconds")
        return self._publish(event_id,title,body,ttl,agent,severity)

    def notify(self,event_id,title,body,*,agent="",severity="normal"):
        """Store an informational event, not an approval."""
        return self._publish(event_id,title,body,None,agent,severity)

    def status(self,receipt):
        """A verified result or an explicit error. No implicit approval on failure."""
        if not isinstance(receipt,Receipt):
            raise ValueError("A valid receipt is required")
        data=self._call("/v1/events/status?"+urlencode({"id":receipt.event_id}))
        if (data.get("id")!=receipt.event_id or data.get("stream")!=receipt.stream
                or data.get("request_digest")!=receipt.request_digest or not isinstance(data.get("state"),str) or data["state"] not in STATES):
            raise RelayError(409,"unverified_receipt")
        state=data["state"]
        if state in {"approved","rejected","command_requested"}:
            choice={"approved":"approve","rejected":"reject","command_requested":"command"}[state]
            decision=data.get("decision")
            if (not isinstance(decision,dict) or decision.get("choice")!=choice
                    or not isinstance(data.get("revision"),str) or not STREAM.fullmatch(data["revision"])
                    or type(decision.get("decided_at")) is not int or type(data.get("expires")) is not int
                    or decision["decided_at"]>=data["expires"]):
                raise RelayError(409,"unverified_decision")
        return data
