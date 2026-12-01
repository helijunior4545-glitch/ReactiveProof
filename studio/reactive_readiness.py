"""Read-only deployment readiness for the three configured testnets."""
import os
import re
from django import forms
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from .reactive_evidence import NETWORKS, rpc
from .reactive_events import quantity
SYSTEM="0x"+"88"*20
PROXY="0x775c9b990ade401060b78d0e98684eef8d2466c1"

class ReadinessForm(forms.Form):
    signer=forms.RegexField(r"\A0x[0-9a-fA-F]{40}\Z",max_length=42)
    origin_budget=forms.IntegerField(min_value=1,max_value=2**256-1)
    reaction_budget=forms.IntegerField(min_value=1,max_value=2**256-1)
    destination_budget=forms.IntegerField(min_value=1,max_value=2**256-1)
    def clean_signer(self):
        address=self.cleaned_data["signer"].lower()
        if int(address,16)==0:
            raise forms.ValidationError("Nonzero signer required.")
        return address

@csrf_protect
@require_POST
def deployment_readiness(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error":"Operator access required"},status=403)
    form=ReadinessForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    data=form.cleaned_data
    stages=[]
    for stage,chain,key in NETWORKS:
        budget=data[stage+"_budget"]
        result={"stage":stage,"chain_id":chain,"budget_wei":str(budget)}
        stages.append(result)
        url=os.getenv(key,"")
        if not url:
            result["status"]="not_configured"
            continue
        try:
            if quantity(rpc(url,"eth_chainId",[]))!=chain:
                result["status"]="wrong_chain"
                continue
            balance=quantity(rpc(url,"eth_getBalance",[data["signer"],"latest"]))
            result["balance_wei"]=str(balance)
            infra={"reaction":SYSTEM,"destination":PROXY}.get(stage)
            if infra:
                code=rpc(url,"eth_getCode",[infra,"latest"])
                if not isinstance(code,str) or not re.fullmatch(r"0x(?:[0-9a-fA-F]{2})+",code):
                    result["status"]="infrastructure_unconfirmed"
                    continue
            result["status"]="budget_met" if balance>=budget else "insufficient_balance"
        except Exception:
            result["status"]="rpc_error"
    return JsonResponse({"schema":"reactiveproof.readiness.v1","signer":data["signer"],"stages":stages,
        "configured_budget_met":all(s["status"]=="budget_met" for s in stages),
        "deployment_verified":False,"limitation":"Read-only balance and infrastructure code checks against operator-supplied budgets. No gas estimation, signer ownership, subscription or callback verification."})
