"""Find a bounded cross-chain trace from a specific origin receipt."""
import os
from django import forms
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from .reactive_evidence import inspect_receipt, NETWORKS
from .reactive_events import scan
from .reactive_correlation import topic, hexword, keccak, word, correlate

class TraceForm(forms.Form):
    kind=forms.ChoiceField(choices=[(k,k) for k in ("signal","incoming","outgoing")])
    origin=forms.RegexField(r"\A0x[0-9a-fA-F]{64}\Z",max_length=66)
    origin_contract=forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    reaction_contract=forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    destination_contract=forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    wallet=forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    minimum=forms.IntegerField(min_value=0,max_value=2**256-1)
    log_index=forms.IntegerField(min_value=0,max_value=2**256-1)
    blocks=forms.IntegerField(min_value=1,max_value=500)
    reaction_end=forms.IntegerField(min_value=0,max_value=2**64-1,required=False)
    destination_end=forms.IntegerField(min_value=0,max_value=2**64-1,required=False)

    def clean(self):
        data=super().clean()
        for key in ("origin_contract","reaction_contract","destination_contract","wallet"):
            if data.get(key) and int(data[key],16)==0:
                self.add_error(key,"Nonzero address required.")
        return data

def origin_event(receipt, plan):
    signature="Signal(address,uint256,uint256)" if plan["kind"]=="signal" else "Transfer(address,address,uint256)"
    expected_topic=topic(signature)
    matches=[l for l in receipt["logs"] if isinstance(l,dict) and str(l.get("address","")).lower()==plan["origin_contract"].lower()
             and isinstance(l.get("topics"),list) and l["topics"] and str(l["topics"][0]).lower()==expected_topic
             and int(l["logIndex"],16)==plan["log_index"]]
    if len(matches)!=1:
        raise ValueError("Origin event not found")
    log=matches[0]
    if log.get("removed",False) or len(log["topics"])!=3:
        raise ValueError("Malformed origin event")
    ts=[hexword(t) for t in log["topics"]]
    wallet=ts[2 if plan["kind"]=="incoming" else 1]
    if wallet!="0x"+plan["wallet"][2:].lower().zfill(64):
        raise ValueError("Wallet mismatch")
    if plan["kind"]!="signal" and any(int(t,16)>=2**160 for t in ts[1:]):
        raise ValueError("Malformed transfer")
    amount=int(hexword(log["data"]),16)
    event_id="0x"+keccak(word(84532)+word(int(plan["origin_contract"],16))+bytes.fromhex(plan["origin"][2:])+word(plan["log_index"])).hex()
    return event_id,amount

@csrf_protect
@require_POST
def discover_trace(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error":"Operator access required"},status=403)
    form=TraceForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    return JsonResponse(trace_execution(form.cleaned_data))

def trace_execution(plan):
    """Run one bounded read-only trace with validated parameters."""
    plan=dict(plan)
    plan["origin"]=plan["origin"].lower()
    report={"schema":"reactiveproof.trace-discovery.v1","status":"incomplete","correlation_verified":False,
            "stages":[],"limitation":"Bounded RPC search; missing events do not prove callback failure. Receipt correlation does not prove finality, deployed bytecode or callback authenticity."}
    raw={}
    networks={stage:(chain,os.getenv(key,"")) for stage,chain,key in NETWORKS}
    chain,url=networks["origin"]
    first={"stage":"origin","chain_id":chain,"transaction":plan["origin"]}
    if not url:
        report["stages"].append(dict(first,status="not_configured"))
        return report
    try:
        first.update(inspect_receipt(url,chain,plan["origin"],raw,"origin"))
    except Exception:
        first["status"]="rpc_error"
    report["stages"].append(first)
    if first["status"]!="success":
        return report
    try:
        event_id,amount=origin_event(raw["origin"],plan)
    except (ValueError,KeyError,TypeError,OverflowError):
        first["status"]="event_mismatch"
        return report
    report["event_id"]=event_id
    report["value_raw"]=str(amount)
    if amount<plan["minimum"]:
        report["status"]="below_threshold"
        return report
    for stage,kind,end_key in (("reaction","reaction","reaction_end"),("destination","callback","destination_end")):
        chain,url=networks[stage]
        item={"stage":stage,"chain_id":chain}
        report["stages"].append(item)
        if not url:
            item["status"]="not_configured"
            continue
        try:
            result=scan(url,{"kind":kind,"contract":plan[stage+"_contract"],"wallet":plan["wallet"],
                        "blocks":plan["blocks"],"end_block":plan[end_key],"minimum":0,"event_id":event_id})
            item.update(from_block=result["from_block"],to_block=result["to_block"])
            matches=result["events"]
            if len(matches)!=1:
                item.update(status="not_found_in_window" if not matches else "ambiguous",count=len(matches))
                continue
            item["transaction"]=matches[0]["transaction"]
            item.update(inspect_receipt(url,chain,item["transaction"],raw,stage))
        except Exception:
            item["status"]="rpc_error"
    if len(raw)==3 and all(s["status"]=="success" for s in report["stages"]):
        try:
            report["correlation"]=correlate(raw,plan)
        except (ValueError,KeyError,TypeError,OverflowError):
            report["status"]="mismatch"
        else:
            report["status"]="matched"
            report["correlation_verified"]=True
    return report
