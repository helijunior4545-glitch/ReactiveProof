"""Validate and preview an ERC-20 monitoring configuration without sending transactions."""
from django import forms
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

class TransferPlanForm(forms.Form):
    token = forms.RegexField(r"^0x[0-9a-fA-F]{40}$", max_length=42)
    wallet = forms.RegexField(r"^0x[0-9a-fA-F]{40}$", max_length=42)
    direction = forms.ChoiceField(choices=[("incoming","Incoming"),("outgoing","Outgoing")])
    minimum = forms.IntegerField(min_value=0, max_value=2**256-1)
    sample = forms.IntegerField(min_value=0, max_value=2**256-1)
    def clean(self):
        data=super().clean()
        for field in ("token","wallet"):
            if data.get(field,"").lower()=="0x"+"0"*40:
                self.add_error(field,"Zero address is not supported.")
        return data

@csrf_protect
@require_POST
def transfer_plan(request):
    form=TransferPlanForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    d=form.cleaned_data
    matched=d["sample"]>=d["minimum"]
    return JsonResponse({"schema":"reactiveproof.transfer-plan.v1","mode":"simulation","live":False,
        "origin_chain":84532,"destination_chain":1301,"trigger":"erc20_transfer",
        "token":d["token"].lower(),"wallet":d["wallet"].lower(),"direction":d["direction"],
        "minimum_raw":str(d["minimum"]),"sample_raw":str(d["sample"]),"matched":matched,
        "expected_action":"record_alert" if matched else "none","transactions":[],
        "requires_deployment":True})
