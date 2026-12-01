#!/usr/bin/env python3
"""Import an exported workflow plan without sourcing or evaluating user content."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

MAX_BYTES=65536
ADDRESS=re.compile(r"0x[0-9a-fA-F]{40}")
UINT=re.compile(r"(?:0|[1-9][0-9]{0,77})")

def address(value):
    if not isinstance(value,str) or not ADDRESS.fullmatch(value) or int(value,16)==0:
        raise ValueError("Expected a nonzero public address")
    return value.lower()

def uint(value):
    if not isinstance(value,str) or not UINT.fullmatch(value) or int(value)>=2**256:
        raise ValueError("Expected canonical uint256 decimal string")
    return value

def plan_env(plan):
    if not isinstance(plan,dict) or plan.get("schema")!="reactiveproof.workflow.v1":
        raise ValueError("Unsupported workflow schema")
    kind=plan.get("kind")
    if kind not in ("signal","incoming","outgoing"):
        raise ValueError("Unsupported trigger")
    wallet=address(plan.get("wallet"))
    threshold=uint(plan.get("minimum"))
    env={"AUTOMATION_KIND":"signal" if kind=="signal" else "erc20_transfer",
         "WATCHED_USER":wallet,"THRESHOLD":threshold}
    if kind!="signal":
        env.update(TOKEN_ADDRESS=address(plan.get("token")),TRANSFER_DIRECTION=kind)
    elif plan.get("token") not in ("",None):
        raise ValueError("Signal must not specify a token")
    # Rebuild only the public allowlist. Never trust embedded deployment environment,
    # live flags, commands, secrets, or arbitrary graph structure.
    expected=[{"id":"trigger","type":kind,"chain_id":84532},
              {"id":"condition","type":"minimum_amount","chain_id":5318007},
              {"id":"action","type":"record_alert","chain_id":1301}]
    if plan.get("nodes")!=expected or plan.get("edges")!=[["trigger","condition"],["condition","action"]]:
        raise ValueError("Unsupported workflow topology")
    return env

def load_plan(path):
    with Path(path).open("rb") as stream:
        raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Workflow plan too large")
    return plan_env(json.loads(raw))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("--deploy",action="store_true",help="Send testnet deployments using the local encrypted keystore")
    args=parser.parse_args()
    try:
        public=load_plan(args.plan)
    except (ValueError,OSError,TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(public,indent=2),flush=True)
    if not args.deploy:
        print("Validation only; no transaction sent.")
        return 0
    if os.getenv("CONFIRM_TESTNET_DEPLOY")!="YES":
        parser.error("Explicit CONFIRM_TESTNET_DEPLOY=YES is required")
    env=os.environ.copy()
    for key in ("TOKEN_ADDRESS","TRANSFER_DIRECTION"):
        env.pop(key,None)
    env.update(public)
    return subprocess.run(["bash",str(Path(__file__).with_name("deploy-smart-alert.sh"))],env=env,check=False).returncode

if __name__=="__main__":
    raise SystemExit(main())
