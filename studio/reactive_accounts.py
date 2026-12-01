from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from .models import AutomationRule
from .reactive_rules import RuleForm

def serialize(rule):
    return {"id":str(rule.pk),"name":rule.name,"threshold":rule.threshold,"status":"draft"}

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
    return JsonResponse(serialize(qs.create(owner=request.user,**form.cleaned_data)),status=201)

@csrf_protect
@require_http_methods(["GET","POST","DELETE"])
def account_rule(request,pk):
    if not request.user.is_authenticated:
        return JsonResponse({"error":"Authentication required"},status=401)
    rule=AutomationRule.objects.filter(owner=request.user,pk=pk).first()
    if rule is None:
        return JsonResponse({"error":"Not found"},status=404)
    if request.method=="DELETE":
        rule.delete()
        return JsonResponse({},status=200)
    if request.method=="POST":
        form=RuleForm(request.POST)
        if not form.is_valid():
            return JsonResponse({"errors":form.errors.get_json_data()},status=400)
        rule.name=form.cleaned_data["name"]
        rule.threshold=form.cleaned_data["threshold"]
        rule.save(update_fields=["name","threshold","updated_at"])
    return JsonResponse(serialize(rule))
