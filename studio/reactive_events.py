"""Bounded, staff-only event discovery using configured testnet RPCs."""
import os
import re
from django import forms
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect
from .reactive_evidence import rpc
from .reactive_correlation import topic, hexword, keccak, word

EVENTS = {
    "signal": (84532, "REACTIVE_ORIGIN_RPC", "Signal(address,uint256,uint256)", 1, 64),
    "incoming": (84532, "REACTIVE_ORIGIN_RPC", "Transfer(address,address,uint256)", 2, 64),
    "outgoing": (84532, "REACTIVE_ORIGIN_RPC", "Transfer(address,address,uint256)", 1, 64),
    "reaction": (5318007, "REACTIVE_OMNI_RPC", "Requested(bytes32,address,uint256)", 2, 64),
    "callback": (1301, "REACTIVE_DESTINATION_RPC", "AlertRecorded(bytes32,address,uint256,uint256)", 2, 128),
}
MAX_BLOCKS = 500
MAX_EVENTS = 200

class EventQuery(forms.Form):
    kind = forms.ChoiceField(choices=[(k,k) for k in EVENTS])
    contract = forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    wallet = forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    blocks = forms.IntegerField(min_value=1,max_value=MAX_BLOCKS)
    end_block = forms.IntegerField(min_value=0,max_value=2**64-1,required=False)
    minimum = forms.IntegerField(min_value=0,max_value=2**256-1,required=False)

    def clean(self):
        data=super().clean()
        for k in ("contract","wallet"):
            if data.get(k) and int(data[k],16)==0:
                self.add_error(k,"Nonzero address required")
        return data

def quantity(value):
    if not isinstance(value,str) or not re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})",value):
        raise ValueError("Malformed RPC quantity")
    return int(value,16)

def scan(url, data):
    chain,_,signature,wallet_pos,size=EVENTS[data["kind"]]
    if quantity(rpc(url,"eth_chainId",[]))!=chain:
        raise ValueError("Wrong chain")
    head=quantity(rpc(url,"eth_blockNumber",[]))
    end=head if data["end_block"] is None else data["end_block"]
    if end>head:
        raise ValueError("End block above chain head")
    start=max(0,end-data["blocks"]+1)
    contract=data["contract"].lower()
    wallet="0x"+data["wallet"][2:].lower().zfill(64)
    signature_hash=topic(signature)
    topics=[signature_hash]+[None]*(wallet_pos-1)+[wallet]
    event_filter=data.get("event_id")
    if event_filter is not None:
        if data["kind"] not in ("reaction","callback"):
            raise ValueError("Event ID filter is only valid for downstream events")
        event_filter=hexword(event_filter)
        topics[1]=event_filter
    raw=rpc(url,"eth_getLogs",[{"address":contract,"fromBlock":hex(start),"toBlock":hex(end),"topics":topics}])
    if not isinstance(raw,list) or len(raw)>MAX_EVENTS:
        raise ValueError("Too many or malformed events; narrow range")
    events=[]
    seen=set()
    for log in raw:
        if not isinstance(log,dict) or log.get("removed",False) or hexword(log["address"],40)!=contract:
            raise ValueError("Unexpected emitter or removed log")
        ts=log["topics"]
        if not isinstance(ts,list) or len(ts)!=3:
            raise ValueError("Unexpected topic count")
        ts=[hexword(t) for t in ts]
        if ts[0]!=signature_hash or ts[wallet_pos]!=wallet:
            raise ValueError("Unexpected signature or wallet")
        if event_filter is not None and ts[1]!=event_filter:
            raise ValueError("Unexpected event identifier")
        if data["kind"] in ("incoming","outgoing") and any(int(t,16)>=2**160 for t in ts[1:]):
            raise ValueError("Malformed transfer address")
        encoded=hexword(log["data"],size)
        block=quantity(log["blockNumber"])
        index=quantity(log["logIndex"])
        tx=hexword(log["transactionHash"])
        block_hash=hexword(log["blockHash"])
        if not start<=block<=end or (block_hash,index) in seen:
            raise ValueError("Unexpected block or duplicate event")
        seen.add((block_hash,index))
        value=int(encoded[2:66],16)
        if value<(data["minimum"] or 0):
            continue
        event_id=ts[1] if data["kind"] in ("reaction","callback") else "0x"+keccak(word(chain)+word(int(contract,16))+bytes.fromhex(tx[2:])+word(index)).hex()
        events.append({"transaction":tx,"block":str(block),"block_hash":block_hash,"log_index":str(index),
                       "event_id":event_id,"wallet":data["wallet"].lower(),"value_raw":str(value)})
    events.sort(key=lambda e:(int(e["block"]),int(e["log_index"])),reverse=True)
    return {"status":"ok","chain_id":chain,"from_block":str(start),"to_block":str(end),"head":str(head),
            "next_end_block":str(start-1) if start else None,"events":events,"count":len(events)}

@csrf_protect
@require_POST
def query_events(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error":"Operator access required"},status=403)
    form=EventQuery(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    data=form.cleaned_data
    chain,key,_,_,_=EVENTS[data["kind"]]
    url=os.getenv(key,"")
    report={"schema":"reactiveproof.event-scan.v1","mode":"rpc_lookup","kind":data["kind"],
            "contract":data["contract"].lower(),"wallet":data["wallet"].lower(),"minimum_raw":str(data["minimum"] or 0),
            "chain_id":chain,"limitation":"Point-in-time log query; not continuous monitoring, finality or cross-chain verification."}
    if not url:
        return JsonResponse(dict(report,status="not_configured",events=[]))
    try:
        report.update(scan(url,data))
    except Exception:
        return JsonResponse(dict(report,status="rpc_error",events=[],message="Query failed or result exceeded limits. Check RPC configuration and narrow the block range."),status=502)
    return JsonResponse(report)
