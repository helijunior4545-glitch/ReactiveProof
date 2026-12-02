from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView, RedirectView
from studio.views import health
from studio.reactive_rules import rules
from studio.reactive_templates import templates
from studio.reactive_transfer import transfer_plan
from studio.reactive_evidence import inspect_execution
from studio.reactive_events import query_events
from studio.reactive_trace import discover_trace
from studio.reactive_readiness import deployment_readiness
from studio.reactive_workflows import workflow_plans
from studio.reactive_public_evidence import LandingView, WorkbenchView, public_evidence
from studio.reactive_evidence_export import receipt_archive, execution_report

from studio.reactive_accounts import account_rules, account_rule

urlpatterns = [
    path('studio/api/public-evidence/', public_evidence, name='reactive_public_evidence'),
    path('studio/evidence/receipts.json', receipt_archive, name='reactive_receipt_archive'),
    path('studio/evidence/report.md', execution_report, name='reactive_execution_report'),
    path('studio/api/deployment-readiness/', deployment_readiness, name='reactive_deployment_readiness'),
    path('studio/api/discover-trace/', discover_trace, name='reactive_discover_trace'),
    path('studio/designer/', TemplateView.as_view(template_name='reactive/designer.html'), name='reactive_designer'),
    path('studio/api/workflows/', workflow_plans, name='reactive_workflow_plans'),
    path('studio/events/', TemplateView.as_view(template_name='reactive/events.html'), name='reactive_events'),
    path('studio/api/events/', query_events, name='reactive_query_events'),
    path('studio/evidence/', TemplateView.as_view(template_name='reactive/evidence.html'), name='reactive_evidence'),
    path('studio/api/inspect-execution/', inspect_execution, name='reactive_inspect_execution'),
    path('studio/wallet-watch/', TemplateView.as_view(template_name='reactive/wallet_watch.html'), name='reactive_wallet_watch'),
    path('studio/api/transfer-plan/', transfer_plan, name='reactive_transfer_plan'),
    path('studio/login/', LoginView.as_view(template_name='reactive/login.html', next_page='/studio/'), name='reactive_login'),
    path('studio/logout/', LogoutView.as_view(next_page='/studio/'), name='reactive_logout'),
    path('studio/api/templates/', templates, name='reactive_templates'),
    path('studio/api/account/rules/', account_rules, name='reactive_account_rules'),
    path('studio/api/account/rules/<uuid:pk>/', account_rule, name='reactive_account_rule'),
    path('studio/api/rules/', rules, name='reactive_rules'),
    path("admin/", admin.site.urls),
    path("", LandingView.as_view(), name="reactive_home"),
    path("studio/", WorkbenchView.as_view(), name="reactive_studio"),
    path("studio/health/", health, name="reactive_health"),
]
