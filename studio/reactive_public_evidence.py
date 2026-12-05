"""Curated public receipt snapshots; never perform RPC calls for public visitors."""
import json
from pathlib import Path
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from .reactive_evidence import ReceiptForm, NETWORKS
from .reactive_correlation import correlate, hexword
from .reactive_workflows import WORKFLOW_CATALOG, boundary_cases

SCHEMA="reactiveproof.public-execution.v1"
MANIFEST=Path(__file__).with_name("public_execution.json")
MAX_BYTES=131072
STAGES=("origin","reaction","destination")
LIMITATION="Operator-published receipt snapshot; not a live RPC check, finality proof, deployed bytecode verification or callback authentication."

def clean_plan(data):
    if not isinstance(data,dict):
        raise ValueError("Invalid evidence parameters")
    form=ReceiptForm(data)
    if not form.is_valid() or not form.cleaned_data.get("kind") or form.cleaned_data.get("log_index") is None:
        raise ValueError("Complete correlation parameters and origin log index required")
    plan=form.cleaned_data
    for key in STAGES+tuple(s+"_contract" for s in STAGES)+("wallet",):
        plan[key]=plan[key].lower()
    return plan

def snapshot_receipt(receipt,plan,stage):
    if receipt.get("status")!="0x1" or hexword(receipt["transactionHash"])!=plan[stage]:
        raise ValueError("Transaction mismatch or failure")
    block=receipt["blockNumber"]
    if not isinstance(block,str) or not block.startswith("0x") or len(block)>66 or int(block,16)<0:
        raise ValueError("Invalid block")
    logs=receipt["logs"]
    if not isinstance(logs,list) or len(logs)>512:
        raise ValueError("Invalid or excessive logs")
    selected=[]
    for log in logs:
        if not isinstance(log,dict):
            raise ValueError("Malformed log")
        if str(log.get("address","")).lower()!=plan[stage+"_contract"]:
            continue
        topics=log["topics"]
        if not isinstance(topics,list) or len(topics)>4:
            raise ValueError("Invalid topics")
        data=log["data"]
        if not isinstance(data,str) or len(data)>8194 or not data.startswith("0x"):
            raise ValueError("Invalid log data")
        bytes.fromhex(data[2:])
        index=log["logIndex"]
        if not isinstance(index,str) or not index.startswith("0x") or len(index)>66 or int(index,16)<0:
            raise ValueError("Invalid log index")
        if "transactionHash" in log and hexword(log["transactionHash"])!=plan[stage]:
            raise ValueError("Log transaction mismatch")
        if log.get("removed",False):
            raise ValueError("Removed log")
        selected.append({"address":plan[stage+"_contract"],"topics":[hexword(t) for t in topics],
                         "data":data.lower(),"logIndex":hex(int(index,16))})
    return {"status":"0x1","transactionHash":plan[stage],"blockNumber":hex(int(block,16)),"logs":selected}

def summarize(manifest):
    if not isinstance(manifest,dict) or manifest.get("schema")!=SCHEMA:
        raise ValueError("Unsupported manifest")
    execution=manifest["execution"]
    if execution is None:
        return {"schema":SCHEMA,"status":"not_published","execution":None}
    plan=clean_plan(execution["plan"])
    receipts={s:snapshot_receipt(execution["receipts"][s],plan,s) for s in STAGES}
    result=correlate(receipts,plan)
    stages=[{"stage":s,"chain_id":chain,"contract":plan[s+"_contract"],"transaction":plan[s],
             "block":str(int(receipts[s]["blockNumber"],16))} for s,chain,_ in NETWORKS]
    return {"schema":SCHEMA,"status":"published_snapshot","execution":{"kind":plan["kind"],"wallet":plan["wallet"],
             "minimum_raw":str(plan["minimum"]),"origin_log_index":result["origin_log_index"],
             "event_id":result["event_id"],"value_raw":result["value_raw"],"stages":stages,
             "correlation_verified_in_snapshot":True,"live_rpc_verified":False,"limitation":LIMITATION}}

def read_manifest():
    with MANIFEST.open("rb") as stream:
        raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Oversized manifest")
    return json.loads(raw)

def load_public():
    try:
        return summarize(read_manifest())
    except (OSError,ValueError,TypeError,KeyError,OverflowError,AttributeError):
        return {"schema":SCHEMA,"status":"unavailable","execution":None}

@require_GET
def public_evidence(request):
    return JsonResponse(load_public())

@method_decorator(never_cache, name='dispatch')
class WorkbenchView(TemplateView):
    template_name="reactive/workbench.html"
    def get_context_data(self,**kwargs):
        context=super().get_context_data(**kwargs)
        context["workflow_catalog"]=WORKFLOW_CATALOG
        context["transfer_demo_minimum"] = 100
        context["transfer_demo_cases"] = boundary_cases(context["transfer_demo_minimum"])[:2]
        context["public_evidence"]=load_public()
        return context

class LandingView(TemplateView):
    template_name="reactive/home.html"
    def get_context_data(self, **kwargs):
        context=super().get_context_data(**kwargs)
        context["public_evidence"]=load_public()
        return context
