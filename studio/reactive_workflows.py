"""Visual workflow plans. Session drafts and deterministic previews, not live activation."""
import uuid
from django import forms
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

SESSION_KEY="reactive_visual_workflows_v1"
MAX_DRAFTS=20
ADDRESS=r"\A0x[0-9a-fA-F]{40}\Z"

class RawAmount(forms.RegexField):
    def __init__(self):
        super().__init__(r"\A(?:0|[1-9][0-9]{0,77})\Z",max_length=78)
    def clean(self,value):
        value=super().clean(value)
        if int(value)>=2**256:
            raise forms.ValidationError("Amount exceeds uint256.")
        return value

class WorkflowForm(forms.Form):
    name=forms.CharField(max_length=80)
    kind=forms.ChoiceField(choices=[("signal","Signal"),("incoming","Incoming transfer"),("outgoing","Outgoing transfer")])
    wallet=forms.RegexField(ADDRESS,max_length=42)
    token=forms.RegexField(ADDRESS,max_length=42,required=False)
    minimum=RawAmount()
    sample=RawAmount()
    def clean(self):
        data=super().clean()
        if data.get("wallet") and int(data["wallet"],16)==0:
            self.add_error("wallet","Nonzero wallet required.")
        if data.get("kind") in ("incoming","outgoing"):
            if not data.get("token") or int(data["token"],16)==0:
                self.add_error("token","Nonzero token contract required.")
        elif data.get("token"):
            self.add_error("token","Signal does not accept a token contract.")
        return data

def make_plan(data):
    kind=data["kind"]
    wallet=data["wallet"].lower()
    token=data["token"].lower()
    matched=int(data["sample"])>=int(data["minimum"])
    env={"AUTOMATION_KIND":"signal" if kind=="signal" else "erc20_transfer",
         "WATCHED_USER":wallet,"THRESHOLD":data["minimum"]}
    if kind!="signal":
        env.update(TOKEN_ADDRESS=token,TRANSFER_DIRECTION=kind)
    return {"schema":"reactiveproof.workflow.v1","name":data["name"],"kind":kind,
            "wallet":wallet,"token":token,"minimum":data["minimum"],"sample":data["sample"],
            "nodes":[{"id":"trigger","type":kind,"chain_id":84532},
                     {"id":"condition","type":"minimum_amount","chain_id":5318007},
                     {"id":"action","type":"record_alert","chain_id":1301}],
            "edges":[["trigger","condition"],["condition","action"]],
            "preview":{"mode":"simulation","matched":matched,"expected_action":"record_alert" if matched else "none",
                       "assumption":"A matching, correctly encoded origin event is assumed.","transactions":[]},
            "deployment":{"status":"not_deployed","environment":env,"requires_funded_signer":True},
            "live":False}

@csrf_protect
@require_http_methods(["GET","POST"])
def workflow_plans(request):
    drafts=request.session.get(SESSION_KEY,[])
    if request.method=="GET":
        return JsonResponse({"drafts":drafts,"scope":"session","limit":MAX_DRAFTS})
    action=request.POST.get("action","preview")
    draft_id=request.POST.get("id","")
    existing=next((d for d in drafts if d["id"]==draft_id),None)
    if action=="delete":
        if existing is None:
            return JsonResponse({"error":"Draft not found"},status=404)
        request.session[SESSION_KEY]=[d for d in drafts if d["id"]!=draft_id]
        return JsonResponse({"deleted":draft_id})
    if action not in ("preview","save"):
        return JsonResponse({"error":"Unknown action"},status=400)
    form=WorkflowForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    plan=make_plan(form.cleaned_data)
    if action=="preview":
        return JsonResponse(plan)
    if draft_id and existing is None:
        return JsonResponse({"error":"Draft not found"},status=404)
    if existing is None and len(drafts)>=MAX_DRAFTS:
        return JsonResponse({"error":"Session draft limit reached"},status=409)
    saved={"id":draft_id or str(uuid.uuid4()),"plan":plan}
    request.session[SESSION_KEY]=[saved if d["id"]==draft_id else d for d in drafts] if existing else drafts+[saved]
    return JsonResponse(saved,status=200 if existing else 201)
