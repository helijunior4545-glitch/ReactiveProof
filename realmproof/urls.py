from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView, RedirectView
from studio.views import health
from studio.reactive_rules import rules
from studio.reactive_templates import templates

from studio.reactive_accounts import account_rules, account_rule

urlpatterns = [
    path('studio/api/templates/', templates, name='reactive_templates'),
    path('studio/api/account/rules/', account_rules, name='reactive_account_rules'),
    path('studio/api/account/rules/<uuid:pk>/', account_rule, name='reactive_account_rule'),
    path('studio/api/rules/', rules, name='reactive_rules'),
    path("admin/", admin.site.urls),
    path("", TemplateView.as_view(template_name="reactive/home.html"), name="reactive_home"),
    path("studio/", TemplateView.as_view(template_name="reactive/studio.html"), name="reactive_studio"),
    path("studio/health/", health, name="reactive_health"),
]
