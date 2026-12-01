"""Operator-only, read-only receipt inspection. No signing or user-supplied RPC URLs."""
import json
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from django import forms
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

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def rpc(url, method, params):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Invalid RPC configuration")
    body = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    request = Request(url, data=body, headers={"Content-Type":"application/json","Accept":"application/json"})
    with build_opener(NoRedirect()).open(request, timeout=3) as response:
        raw = response.read(262145)
    if len(raw)>262144:
        raise ValueError("RPC response too large")
    payload=json.loads(raw)
    if not isinstance(payload,dict) or payload.get("id")!=1 or "error" in payload or "result" not in payload:
        raise ValueError("Invalid RPC response")
    return payload["result"]

def inspect_receipt(url, chain_id, tx):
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
    for label, chain_id, key in NETWORKS:
        tx=form.cleaned_data[label].lower()
        url=os.getenv(key,"")
        if not url:
            result={"status":"not_configured","transaction":tx}
        else:
            try:
                result=inspect_receipt(url,chain_id,tx)
            except Exception:
                # Never expose URLs, credentials or remote error payloads.
                result={"status":"rpc_error","transaction":tx}
        results.append({"stage":label,"chain_id":chain_id,**result})
    return JsonResponse({"schema":"reactiveproof.receipt-inspection.v1","mode":"rpc_lookup",
                         "correlation_verified":False,"receipts":results,
                         "limitation":"Individual receipt lookup only; no cross-chain correlation, finality or callback authenticity claim."})
