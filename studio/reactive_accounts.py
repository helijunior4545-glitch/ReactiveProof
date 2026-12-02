from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.db import transaction
from .models import AutomationRule, AutomationAudit
from .reactive_rules import RuleForm

def serialize(rule):
    return {"id":str(rule.pk),"name":rule.name,"threshold":rule.threshold,"status":rule.status}

@never_cache
@transaction.atomic
@csrf_protect
@require_http_methods(["GET","POST"])
def account_rules(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error":"Authentication required"},status=401)
    qs=AutomationRule.objects.filter(owner=request.user)
    if request.method=="GET":
        return JsonResponse({"rules":[serialize(r) for r in qs.order_by("-created_at")[:100]]})
    form=RuleForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors.get_json_data()},status=400)
    rule = qs.create(owner=request.user,**form.cleaned_data)
    audit(rule, "created")
    return JsonResponse(serialize(rule),status=201)

@never_cache
@transaction.atomic
@csrf_protect
@require_http_methods(["GET","POST","DELETE"])
def account_rule(request,pk):
    if not request.user.is_authenticated:
        return JsonResponse({"error":"Authentication required"},status=401)
    rule=AutomationRule.objects.select_for_update().filter(owner=request.user,pk=pk).first()
    if rule is None:
        return JsonResponse({"error":"Not found"},status=404)
    if request.method=="DELETE":
        if rule.status != "draft":
            return JsonResponse({"error":"Only drafts may be deleted"},status=409)
        audit(rule, "deleted")
        rule.delete()
        return JsonResponse({},status=200)
    if request.method=="POST":
        action = request.POST.get("action")
        if action:
            transitions = {("draft","request_deployment"):"pending_deployment", ("pending_deployment","cancel"):"cancelled", ("cancelled","reopen"):"draft"}
            target = transitions.get((rule.status, action))
            if target is None:
                return JsonResponse({"error":"Invalid transition"},status=409)
            rule.status = target
            rule.save(update_fields=["status","updated_at"])
            audit(rule, action)
            return JsonResponse(serialize(rule))
        if rule.status != "draft":
            return JsonResponse({"error":"Only drafts may be edited"},status=409)
        form=RuleForm(request.POST)
        if not form.is_valid():
            return JsonResponse({"errors":form.errors.get_json_data()},status=400)
        rule.name=form.cleaned_data["name"]
        rule.threshold=form.cleaned_data["threshold"]
        rule.save(update_fields=["name","threshold","updated_at"])
        audit(rule, "edited")
    return JsonResponse(serialize(rule))


def audit(rule, action):
    AutomationAudit.objects.create(owner=rule.owner, rule_id=rule.pk, action=action, snapshot=serialize(rule))
