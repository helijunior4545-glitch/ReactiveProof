"""Preset configurations for the existing Smart Alert engine."""
from django.http import JsonResponse
from django.views.decorators.http import require_GET

PRESETS = (
    ("activity", "Activity alert", 1, "Record a positive signal."),
    ("milestone", "Milestone alert", 100, "Record a signal reaching 100 units."),
    ("high_value", "High-value signal alert", 1000, "Record a signal reaching 1000 units."),
)

@require_GET
def templates(request):
    return JsonResponse({"live": False, "templates": [
        {"id": key, "name": name, "threshold": threshold, "description": description,
         "trigger": "origin_signal", "action": "record_alert",
         "origin_chain": 84532, "destination_chain": 1301,
         "status": "draft", "requires_deployment": True}
        for key, name, threshold, description in PRESETS
    ]})
