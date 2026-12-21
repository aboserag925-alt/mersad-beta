"""Real MCP stdio protocol integration using a disposable local relay."""
import asyncio
import json
import os
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"server"))
import relay

R,W,D="r"*40,"w"*40,"d"*40
async def smoke():
    with tempfile.TemporaryDirectory() as temp:
        http=relay.make_server(0,str(Path(temp)/"relay.sqlite3"),R,W,D)
        thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
        url=f"http://127.0.0.1:{http.server_address[1]}"
        try:
            # Do not pass the human decision token to the MCP subprocess.
            env={"MERSAD_URL":url,"MERSAD_READ_TOKEN":R,"MERSAD_WRITE_TOKEN":W,"MERSAD_ALLOW_LOOPBACK":"1"}
            params=StdioServerParameters(command=sys.executable,args=["-m","mersad_sdk.mcp_server"],cwd=str(ROOT),env=env)
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    tools={t.name for t in (await session.list_tools()).tools}
                    assert tools=={"request_approval","publish_notification","check_status"},tools
                    async def call(name,args):
                        out=await session.call_tool(name,args)
                        assert not out.isError,out
                        return out.structuredContent or json.loads(out.content[0].text)
                    result=await call("request_approval",{"event_id":"mcp-1","title":"Review demo","body":"No real operation"})
                    assert result["state"]=="submitted",result
                    receipt=result["receipt"];args={k:receipt[k] for k in ("event_id","stream","request_digest")}
                    pending=await call("check_status",args)
                    assert pending["state"]=="pending",pending
                    # Human-role fixture is outside the MCP process, not an MCP tool.
                    request=urllib.request.Request(url+"/v1/decisions",headers={"Authorization":"Bearer "+D,"Content-Type":"application/json"},
                        data=json.dumps({"id":"mcp-1","stream":receipt["stream"],"revision":pending["revision"],"choice":"approve","note":""}).encode())
                    with urllib.request.urlopen(request,timeout=5) as response:assert response.status==201
                    assert (await call("check_status",args))["state"]=="approved"
                    assert (await call("check_status",{**args,"request_digest":"0"*64}))["state"]=="unconfirmed"
                    assert (await call("request_approval",{"event_id":"mcp-1","title":"Review demo","body":"Changed"}))["state"]=="error"
                    assert (await call("publish_notification",{"event_id":"mcp-notice","title":"Notice","body":"Info"}))["state"]=="submitted"
        finally:
            http.shutdown();http.server_close();thread.join()
    print("PASS: real MCP stdio, only three tools, human-only decision, exact-request verification, conflict rejection")

if __name__=="__main__":
    asyncio.run(smoke())
