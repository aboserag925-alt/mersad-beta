"""Optional stdio MCP tools. Only read and publish capabilities."""
import os
from .client import Client, Receipt, RelayError, UncertainDelivery

def build_server(client):
    from mcp.server.fastmcp import FastMCP
    server=FastMCP("Mersad",instructions="Request human decisions and check receipts. A written command is review input, not approval. Never execute actions based on this server alone.")

    @server.tool()
    def request_approval(event_id:str,title:str,body:str,ttl:int=600)->dict:
        """Ask a human for approval using a stable unique event_id. The receipt is not approval."""
        try:
            return {"state":"submitted","receipt":client.request_approval(event_id,title,body,ttl=ttl).as_dict()}
        except UncertainDelivery as err:
            return {"state":"unconfirmed","receipt":err.receipt.as_dict()}
        except RelayError as err:
            return {"state":"error","code":err.code,"http_status":err.status}
        except (ValueError,OSError):
            return {"state":"error","code":"unavailable_or_invalid"}

    @server.tool()
    def publish_notification(event_id:str,title:str,body:str)->dict:
        """Record a notification, never an approval or an external push."""
        try:
            return {"state":"submitted","receipt":client.notify(event_id,title,body).as_dict()}
        except UncertainDelivery as err:
            return {"state":"unconfirmed","receipt":err.receipt.as_dict()}
        except RelayError as err:
            return {"state":"error","code":err.code,"http_status":err.status}
        except (ValueError,OSError):
            return {"state":"error","code":"unavailable_or_invalid"}

    @server.tool()
    def check_status(event_id:str,stream:str,request_digest:str)->dict:
        """Read the verified status of an exact request. Treat uncertain/command_requested as not approved."""
        try:
            return client.status(Receipt(event_id,stream,request_digest))
        except RelayError as err:
            return {"state":"unconfirmed","code":err.code,"http_status":err.status}
        except (ValueError,OSError):
            return {"state":"unconfirmed","code":"unavailable_or_invalid"}

    return server

def main():
    if os.environ.get("MERSAD_DECISION_TOKEN"):
        raise SystemExit("Do not give the agent adapter a decision token")
    client=Client(os.environ.get("MERSAD_URL",""),os.environ.get("MERSAD_READ_TOKEN",""),os.environ.get("MERSAD_WRITE_TOKEN",""),
                  allow_loopback=os.environ.get("MERSAD_ALLOW_LOOPBACK")=="1")
    build_server(client).run(transport="stdio")

if __name__=="__main__":
    main()
