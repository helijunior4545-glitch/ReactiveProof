"""Session-isolated draft rules; no blockchain activation."""
import uuid
from django import forms
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect

class RuleForm(forms.Form):
    name = forms.CharField(max_length=80)
    threshold = forms.IntegerField(min_value=0,max_value=10**9)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def rules(request):
    items = request.session.get("reactive_drafts_v1", [])
    if request.method == "GET":
        return JsonResponse({"rules":items,"scope":"session","live":False})
    form = RuleForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    if len(items) >= 20:
        return JsonResponse({"error":"Draft limit reached"},status=409)
    rule = {"id":str(uuid.uuid4()),"name":form.cleaned_data["name"],"threshold":form.cleaned_data["threshold"],"trigger":"origin_signal","action":"record_alert","origin_chain":84532,"destination_chain":1301,"status":"draft"}
    request.session["reactive_drafts_v1"] = items + [rule]
    return JsonResponse(rule,status=201)
