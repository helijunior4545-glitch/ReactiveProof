"""Discover a deployed automation's reaction and callback from its origin receipt."""
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.core.management import call_command
from studio.reactive_trace import TraceForm, trace_execution, MAX_TRACE_WINDOWS
from studio.reactive_evidence import RPC_TRANSPORT
from studio.reactive_cast_rpc import cast_rpc
from studio.reactive_correlation import topic, hexword

KEYS={"ORIGIN_ADDRESS","REACTOR_ADDRESS","DESTINATION_ADDRESS","AUTOMATION_KIND",
      "TRANSFER_DIRECTION","WATCHED_USER","THRESHOLD"}

def bounded_read(path,limit):
    with Path(path).open("rb") as stream:
        raw=stream.read(limit+1)
    if len(raw)>limit:
        raise ValueError("Input exceeds size limit")
    return raw.decode("utf-8")

def load_deployment(path):
    data={}
    for line in bounded_read(path,8192).splitlines():
        if not line.strip():
            continue
        key,sep,value=line.partition("=")
        if not sep or key not in KEYS or key in data:
            raise ValueError("Unknown or duplicate deployment field")
        data[key]=value
    if set(data)!=KEYS:
        raise ValueError("Incomplete deployment address file")
    if data["AUTOMATION_KIND"]=="signal" and not data["TRANSFER_DIRECTION"]:
        kind="signal"
    elif data["AUTOMATION_KIND"]=="erc20_transfer" and data["TRANSFER_DIRECTION"] in ("incoming","outgoing"):
        kind=data["TRANSFER_DIRECTION"]
    else:
        raise ValueError("Invalid deployment kind")
    return {"kind":kind,"origin_contract":data["ORIGIN_ADDRESS"],
            "reaction_contract":data["REACTOR_ADDRESS"],"destination_contract":data["DESTINATION_ADDRESS"],
            "wallet":data["WATCHED_USER"],"minimum":data["THRESHOLD"]}

def receipt_parameters(path,plan,index=None):
    receipt=json.loads(bounded_read(path,262144))
    tx=hexword(receipt["transactionHash"])
    signature="Signal(address,uint256,uint256)" if plan["kind"]=="signal" else "Transfer(address,address,uint256)"
    sig=topic(signature)
    indexes=[]
    for log in receipt["logs"]:
        topics=log.get("topics",[])
        if str(log.get("address","")).lower()!=plan["origin_contract"].lower() or not topics or str(topics[0]).lower()!=sig:
            continue
        raw=log["logIndex"]
        if isinstance(raw,bool) or not isinstance(raw,(int,str)):
            raise ValueError("Invalid origin log index")
        n=int(raw,16) if isinstance(raw,str) and raw.startswith("0x") else int(raw)
        if not 0<=n<2**256:
            raise ValueError("Invalid origin log index")
        if index is None or n==index:
            indexes.append(n)
    if len(indexes)!=1:
        raise ValueError("Expected one origin event; specify --log-index if ambiguous")
    return {"origin":tx,"log_index":str(indexes[0])}

class Command(BaseCommand):
    help="Read-only trace from deployment addresses.env and an origin receipt. Optionally export a fresh correlated snapshot."
    def add_arguments(self,parser):
        parser.add_argument("--cast-rpc",action="store_true",help="Use local read-only Foundry Cast RPC transport")
        parser.add_argument("--deployment-dir",required=True)
        parser.add_argument("--origin-receipt",required=True)
        parser.add_argument("--log-index",type=int)
        parser.add_argument("--blocks",type=int,default=500)
        parser.add_argument("--windows",type=int,choices=range(1,MAX_TRACE_WINDOWS+1),default=1,
                            help="Search up to 20 consecutive backward windows per downstream network; stop at first hit")
        parser.add_argument("--reaction-end",type=int)
        parser.add_argument("--destination-end",type=int)
        parser.add_argument("--output",required=True,help="New local trace report path")
        parser.add_argument("--snapshot",help="New local public snapshot path; only written after correlation")
    def handle(self,*args,**options):
        token=RPC_TRANSPORT.set(cast_rpc if options.get("cast_rpc") else None)
        try:
            return self.collect(**options)
        finally:
            RPC_TRANSPORT.reset(token)

    def collect(self,**options):
        output=Path(options["output"])
        snapshot=Path(options["snapshot"]) if options.get("snapshot") else None
        try:
            if output.exists() or (snapshot and (snapshot.exists() or snapshot.resolve()==output.resolve())):
                raise ValueError("Use unused, distinct output paths")
            plan=load_deployment(Path(options["deployment_dir"])/"addresses.env")
            plan.update(receipt_parameters(options["origin_receipt"],plan,options["log_index"]))
            for key in ("blocks","reaction_end","destination_end"):
                if options[key] is not None:
                    plan[key]=options[key]
            form=TraceForm(plan)
            if not form.is_valid():
                raise ValueError("Invalid trace parameters")
            plan=dict(form.cleaned_data,search_windows=options["windows"])
            result=trace_execution(plan)
            with output.open("x",encoding="utf-8") as stream:
                json.dump(result,stream,indent=2)
                stream.write("\n")
        except (OSError,ValueError,KeyError,TypeError,OverflowError,AttributeError):
            raise CommandError("Trace could not be produced: check deployment file, origin receipt, parameters and output path.") from None
        self.stdout.write(json.dumps(result,indent=2))
        if not result["correlation_verified"]:
            raise CommandError("Trace not matched. Report preserved; inspect stage status and search windows. No snapshot published.")
        if snapshot:
            params={k:form.cleaned_data[k] for k in ("kind","origin_contract","reaction_contract","destination_contract","wallet","minimum","log_index")}
            params.update({s["stage"]:s["transaction"] for s in result["stages"]})
            call_command("export_reactive_evidence",output=str(snapshot),**params)
        self.stdout.write(self.style.SUCCESS("Trace matched. Review independently before publishing; no transactions were sent."))
