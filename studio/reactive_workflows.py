"""Visual workflow plans. Session drafts and deterministic previews, not live activation."""
import uuid
import json
from django import forms
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

SESSION_KEY="reactive_visual_workflows_v1"
MAX_DRAFTS=20
WORKFLOW_CATALOG=(
    {"id":"deposit","name":"Incoming payment alert","kind":"incoming","icon":"↓",
     "description":"Watch a token payment arriving at your wallet and record a cross-chain alert.",
     "minimum":"100","sample":"150","required":"Wallet and ERC-20 token contract"},
    {"id":"outgoing","name":"Outgoing transfer alert","kind":"outgoing","icon":"↑",
     "description":"Record an alert when your watched wallet sends a qualifying token amount.",
     "minimum":"100","sample":"150","required":"Wallet and ERC-20 token contract"},
    {"id":"signal","name":"Custom signal alert","kind":"signal","icon":"↗",
     "description":"React when the dedicated Signal contract publishes a qualifying value.",
     "minimum":"100","sample":"150","required":"Wallet; deploy the Signal contract"},
)

def boundary_cases(minimum):
    """Evaluate reachable uint256 neighbors without overflow or float conversion."""
    limit=2**256-1
    cases=[]
    for label,value in (("below",minimum-1),("at",minimum),("above",minimum+1)):
        if 0<=value<=limit:
            cases.append({"case":label,"value_raw":str(value),"matched":value>=minimum,
                          "expected_action":"record_alert" if value>=minimum else "none"})
        else:
            cases.append({"case":label,"value_raw":None,"matched":None,"expected_action":"outside_uint256"})
    return cases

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
                       "assumption":"A matching, correctly encoded origin event is assumed.","transactions":[],
                       "boundary_cases":boundary_cases(int(data["minimum"]))},
            "deployment":{"status":"not_deployed","environment":env,"requires_funded_signer":True},
            "live":False}

@never_cache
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
    if action=="import":
        raw=request.POST.get("plan","")
        if len(raw.encode("utf-8"))>32768:
            return JsonResponse({"error":"Plan exceeds 32 KiB"},status=400)
        try:
            imported=json.loads(raw)
        except (ValueError,RecursionError):
            return JsonResponse({"error":"Invalid workflow JSON"},status=400)
        if not isinstance(imported,dict) or imported.get("schema")!="reactiveproof.workflow.v1":
            return JsonResponse({"error":"Unsupported workflow schema"},status=400)
        keys=("name","kind","wallet","token","minimum","sample")
        if any(not isinstance(imported.get(key),str) for key in keys):
            return JsonResponse({"error":"Workflow parameters must be strings"},status=400)
        form=WorkflowForm({key:imported[key] for key in keys})
        if not form.is_valid():
            return JsonResponse({"errors":form.errors.get_json_data()},status=400)
        return JsonResponse(make_plan(form.cleaned_data))
    if action not in ("preview","save","compare"):
        return JsonResponse({"error":"Unknown action"},status=400)
    form=WorkflowForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    plan=make_plan(form.cleaned_data)
    if action=="preview":
        return JsonResponse(plan)
    if action=="compare":
        if existing is None:
            return JsonResponse({"error":"Baseline draft not found"},status=404)
        baseline_form=WorkflowForm(existing["plan"])
        if not baseline_form.is_valid():
            return JsonResponse({"error":"Invalid baseline draft"},status=400)
        baseline=make_plan(baseline_form.cleaned_data)
        changes=[{"field":key,"before":baseline[key],"after":plan[key]}
                 for key in ("name","kind","wallet","token","minimum","sample") if baseline[key]!=plan[key]]
        sample=int(plan["sample"])
        return JsonResponse({"schema":"reactiveproof.comparison.v1","changes":changes,
            "sample":plan["sample"],"before_matched":sample>=int(baseline["minimum"]),
            "after_matched":sample>=int(plan["minimum"]),
            "trigger_changed":any(baseline[key]!=plan[key] for key in ("kind","wallet","token")),
            "live":False,"transactions":[]})
    if draft_id and existing is None:
        return JsonResponse({"error":"Draft not found"},status=404)
    if existing is None and len(drafts)>=MAX_DRAFTS:
        return JsonResponse({"error":"Session draft limit reached"},status=409)
    saved={"id":draft_id or str(uuid.uuid4()),"plan":plan}
    request.session[SESSION_KEY]=[saved if d["id"]==draft_id else d for d in drafts] if existing else drafts+[saved]
    return JsonResponse(saved,status=200 if existing else 201)
