"""Example only: requests review, then prints a confirmed status without executing."""
import argparse
import json
import os
from mersad_sdk import Client, Receipt, UncertainDelivery

def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_subparsers(dest="operation",required=True)
    start=mode.add_parser("request")
    start.add_argument("event_id")
    start.add_argument("title")
    start.add_argument("body")
    check=mode.add_parser("status")
    check.add_argument("event_id")
    check.add_argument("stream")
    check.add_argument("request_digest")
    args=parser.parse_args()
    client=Client(os.environ["MERSAD_URL"],os.environ["MERSAD_READ_TOKEN"],os.environ["MERSAD_WRITE_TOKEN"],
                  allow_loopback=os.environ.get("MERSAD_ALLOW_LOOPBACK")=="1")
    if args.operation=="request":
        try:
            result={"state":"submitted","receipt":client.request_approval(args.event_id,args.title,args.body).as_dict()}
        except UncertainDelivery as err:
            result={"state":"unconfirmed","receipt":err.receipt.as_dict()}
    else:
        result=client.status(Receipt(args.event_id,args.stream,args.request_digest))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
