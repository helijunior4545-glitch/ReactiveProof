#!/usr/bin/env python3
"""Prepare the first Signal testnet run, using public data only."""
import argparse
import json
from pathlib import Path
from import_workflow import address, uint, plan_env
from testnet_probe import NETWORKS, probe, rpc, quantity

def signal_plan(signer,minimum):
    signer=address(signer)
    minimum=uint(minimum)
    return {"schema":"reactiveproof.workflow.v1","name":"First live Signal alert",
            "kind":"signal","wallet":signer,"token":"","minimum":minimum,"sample":minimum,
            "nodes":[{"id":"trigger","type":"signal","chain_id":84532},
                     {"id":"condition","type":"minimum_amount","chain_id":5318007},
                     {"id":"action","type":"record_alert","chain_id":1301}],
            "edges":[["trigger","condition"],["condition","action"]],"live":False,
            "preview":{"mode":"simulation","matched":True,"transactions":[]}}

def prepare(signer,minimum,budgets=None,call=rpc):
    plan=signal_plan(signer,minimum)
    signer=plan["wallet"]
    if budgets is not None:
        if set(budgets)!={"origin","reaction","destination"}:
            raise ValueError("Supply all three total budgets")
        budgets={k:int(uint(v)) for k,v in budgets.items()}
        if any(v==0 for v in budgets.values()):
            raise ValueError("Budgets must be positive")
    network=probe(call)
    report={"schema":"reactiveproof.first-run-readiness.v1","signer":signer,
            "stages":[],"configured_budget_met":False,"deployment_verified":False,
            "callback_verified":False,"read_only":True,
            "limitation":"Public RPC balance observations only. Budgets are operator inputs, not gas estimates; no keystore ownership, contract funding sufficiency or deployment verified."}
    for stage in network["stages"]:
        key=stage["stage"]
        item={"stage":key,"chain_id":stage["expected_chain"],"rpc":stage["rpc"],
              "network_status":stage["status"],"status":"network_unconfirmed",
              "budget_wei":str(budgets[key]) if budgets is not None else None}
        report["stages"].append(item)
        if stage["status"]!="ok":
            continue
        try:
            # Recheck chain identity at the exact endpoint used for the balance.
            if quantity(call(stage["rpc"],"eth_chainId",[]))!=stage["expected_chain"]:
                item["status"]="wrong_chain"
                continue
            balance=quantity(call(stage["rpc"],"eth_getBalance",[signer,"latest"]))
            item["balance_wei"]=str(balance)
            if budgets is None:
                item["status"]="balance_observed" if balance else "unfunded"
            else:
                missing=max(0,budgets[key]-balance)
                item["shortfall_wei"]=str(missing)
                item["status"]="insufficient_balance" if missing else "budget_met"
        except Exception as exc:
            item["status"]="rpc_error"
            item["error_type"]=type(exc).__name__
    report["configured_budget_met"]=all(s["status"]=="budget_met" for s in report["stages"])
    return plan,report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signer",required=True,help="Public address only")
    parser.add_argument("--minimum",default="100",help="Raw Signal threshold")
    parser.add_argument("--output-dir",required=True,help="New local directory outside the repository")
    for key in ("origin","reaction","destination"):
        parser.add_argument("--"+key+"-budget-wei")
    args=parser.parse_args()
    budgets={key:getattr(args,key+"_budget_wei") for key in ("origin","reaction","destination")}
    if not any(value is not None for value in budgets.values()):
        budgets=None
    elif not all(value is not None for value in budgets.values()):
        parser.error("Provide all three total budgets or none")
    output=Path(args.output_dir).expanduser().resolve()
    root=Path(__file__).resolve().parents[2]
    if output==root or root in output.parents:
        parser.error("Use an output directory outside the repository")
    try:
        if output.exists():
            raise ValueError("Output directory already exists")
        plan,report=prepare(args.signer,args.minimum,budgets)
        plan_env(plan)
        output.mkdir(mode=0o700)
        for name,data in (("signal-plan.json",plan),("readiness.json",report)):
            with (output/name).open("x",encoding="utf-8") as stream:
                json.dump(data,stream,indent=2)
                stream.write("\n")
    except (ValueError,OSError,TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report,indent=2))
    print("Plan saved to:",output/"signal-plan.json")
    print("No transaction sent. Review the activation guide and fund the local signer.")
    if budgets is None:
        return 0 if all(s["status"]=="balance_observed" for s in report["stages"]) else 1
    return 0 if report["configured_budget_met"] else 1

if __name__=="__main__":
    raise SystemExit(main())
