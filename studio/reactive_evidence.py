"""Operator-only, read-only receipt inspection. No signing or user-supplied RPC URLs."""
import json
from contextvars import ContextVar
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from django import forms
from .reactive_correlation import correlate
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

NETWORKS = (
    ("origin", 84532, "REACTIVE_ORIGIN_RPC"),
    ("reaction", 5318007, "REACTIVE_OMNI_RPC"),
    ("destination", 1301, "REACTIVE_DESTINATION_RPC"),
)

class ReceiptForm(forms.Form):
    origin = forms.RegexField(r"\A0x[0-9a-fA-F]{64}\Z", max_length=66)
    reaction = forms.RegexField(r"\A0x[0-9a-fA-F]{64}\Z", max_length=66)
    destination = forms.RegexField(r"\A0x[0-9a-fA-F]{64}\Z", max_length=66)

    kind = forms.ChoiceField(choices=[("signal","Signal"),("incoming","Incoming ERC-20"),("outgoing","Outgoing ERC-20")],required=False)
    origin_contract = forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42,required=False)
    reaction_contract = forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42,required=False)
    destination_contract = forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42,required=False)
    wallet = forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42,required=False)
    minimum = forms.IntegerField(min_value=0,max_value=2**256-1,required=False)
    log_index = forms.IntegerField(min_value=0,max_value=2**256-1,required=False)

    def clean(self):
        data=super().clean()
        fields=("origin_contract","reaction_contract","destination_contract","wallet","minimum","log_index")
        if data.get("kind"):
            for field in fields[:-2]:
                if not data.get(field) or int(data[field],16)==0:
                    self.add_error(field,"A nonzero address is required for correlation.")
            if data.get("minimum") is None:
                self.add_error("minimum","A threshold is required.")
        elif any(data.get(field) not in ("",None) for field in fields):
            self.add_error("kind","Choose an automation kind for correlation.")
        return data

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

RPC_TRANSPORT = ContextVar('reactive_rpc_transport', default=None)

def rpc(url, method, params):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Invalid RPC configuration")
    transport = RPC_TRANSPORT.get()
    if transport is not None:
        return transport(url, method, params)
    body = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    request = Request(url, data=body, headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":"ReactiveProof/1.0"})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        raw = response.read(262145)
    if len(raw)>262144:
        raise ValueError("RPC response too large")
    payload=json.loads(raw)
    if not isinstance(payload,dict) or payload.get("id")!=1 or "error" in payload or "result" not in payload:
        raise ValueError("Invalid RPC response")
    return payload["result"]

def inspect_receipt(url, chain_id, tx, raw_receipts=None, stage=None):
    if int(rpc(url,"eth_chainId",[]),16)!=chain_id:
        raise ValueError("RPC chain mismatch")
    receipt=rpc(url,"eth_getTransactionReceipt",[tx])
    if receipt is None:
        return {"status":"not_found","transaction":tx}
    if not isinstance(receipt,dict) or str(receipt.get("transactionHash","")).lower()!=tx:
        raise ValueError("Receipt transaction mismatch")
    if receipt.get("status") not in ("0x1","0x0"):
        raise ValueError("Unknown receipt status")
    block=receipt.get("blockNumber")
    if not isinstance(block,str) or not re.fullmatch(r"0x[0-9a-fA-F]{1,64}",block):
        raise ValueError("Invalid block")
    logs=receipt.get("logs")
    if not isinstance(logs,list):
        raise ValueError("Invalid receipt logs")
    if raw_receipts is not None:
        raw_receipts[stage]=receipt
    return {"status":"success" if receipt["status"]=="0x1" else "reverted","transaction":tx,
            "block":str(int(block,16)),"log_count":len(logs)}

@csrf_protect
@require_POST
def inspect_execution(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error":"Operator access required"},status=403)
    form=ReceiptForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    results=[]
    raw_receipts={}
    for label, chain_id, key in NETWORKS:
        tx=form.cleaned_data[label].lower()
        url=os.getenv(key,"")
        if not url:
            result={"status":"not_configured","transaction":tx}
        else:
            try:
                result=inspect_receipt(url,chain_id,tx,raw_receipts,label)
            except Exception:
                # Never expose URLs, credentials or remote error payloads.
                result={"status":"rpc_error","transaction":tx}
        results.append({"stage":label,"chain_id":chain_id,**result})
    report={"schema":"reactiveproof.receipt-inspection.v2","mode":"rpc_lookup",
            "correlation_verified":False,"receipts":results,"correlation_status":"not_requested",
            "limitation":"Receipt correlation only; no deployed bytecode, finality or callback authenticity claim."}
    if form.cleaned_data.get("kind"):
        report["correlation_status"]="incomplete"
        if all(r["status"]=="success" for r in results):
            try:
                report["correlation"]=correlate(raw_receipts,form.cleaned_data)
            except (ValueError,KeyError,TypeError,OverflowError):
                report["correlation_status"]="mismatch"
            else:
                report["correlation_status"]="matched"
                report["correlation_verified"]=True
    return JsonResponse(report)
