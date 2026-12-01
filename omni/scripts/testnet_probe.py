#!/usr/bin/env python3
"""Read-only public testnet diagnostic. No wallet, credentials, or transactions."""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

NETWORKS=(
    ("origin",84532,"https://sepolia.base.org",None),
    ("reaction",5318007,"https://lasna-rpc.rnk.dev/","0x"+"88"*20),
    ("destination",1301,"https://sepolia.unichain.org","0x775c9b990ade401060b78d0e98684eef8d2466c1"),
)
LIMIT=262144
READ_FALLBACKS={"origin":("https://base-sepolia-rpc.publicnode.com",)}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def rpc(url,method,params):
    request=Request(url,data=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode(),
                    headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":"ReactiveProof-TestnetProbe/1.1"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        raw=response.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("Response too large")
    data=json.loads(raw)
    if not isinstance(data,dict) or data.get("id")!=1 or "error" in data or "result" not in data:
        raise ValueError("Invalid RPC response")
    return data["result"]

def quantity(value):
    if not isinstance(value,str) or not re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})",value):
        raise ValueError("Invalid quantity")
    return int(value,16)

def probe(call=rpc):
    report={"schema":"reactiveproof.public-testnet-probe.v1","checked_at":datetime.now(timezone.utc).isoformat(),
            "stages":[],"read_only":True,"deployment_verified":False,"callback_verified":False,
            "limitation":"Public RPC observations only; not proof of funding, contract ABI, subscription health, deployment or callback delivery."}
    for stage,expected,url,infra in NETWORKS:
        attempts=[]
        for candidate in (url,*READ_FALLBACKS.get(stage,())):
            item={"stage":stage,"expected_chain":expected,"rpc":candidate,"status":"rpc_error","check":"chain_id"}
            try:
                chain=quantity(call(candidate,"eth_chainId",[]))
                item["observed_chain"]=chain
                if chain!=expected:
                    item["status"]="wrong_chain"
                else:
                    item["check"]="block_number"
                    item["head_block"]=str(quantity(call(candidate,"eth_blockNumber",[])))
                    if infra:
                        item["check"]="infrastructure_code"
                        item["infrastructure_address"]=infra
                        code=call(candidate,"eth_getCode",[infra,"latest"])
                        if not isinstance(code,str) or not re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*",code):
                            raise ValueError("Invalid bytecode")
                        item["code_bytes"]=(len(code)-2)//2
                        if code=="0x":
                            item["status"]="infrastructure_unconfirmed"
                        else:
                            item["status"]="ok"
                    else:
                        item["status"]="ok"
                    if item["status"]=="ok":
                        item["check"]="complete"
            except Exception as error:
                item["error_type"]=type(error).__name__
                if isinstance(error,HTTPError):
                    item["http_status"]=error.code
            attempts.append(item)
            # Only transport/response failures permit read-only fallback.
            # An unexpected chain or absent infrastructure is not masked.
            if item["status"]!="rpc_error":
                break
        report["stages"].append(dict(item,attempts=attempts,fallback_used=item["rpc"]!=url))
    report["all_checks_passed"]=all(s["status"]=="ok" for s in report["stages"])
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,help="New local JSON report")
    args=parser.parse_args()
    with Path(args.output).open("x",encoding="utf-8") as stream:
        report=probe()
        json.dump(report,stream,indent=2)
        stream.write("\n")
    print(json.dumps(report,indent=2))
    return 0 if report["all_checks_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
