from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView, RedirectView
from studio.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", TemplateView.as_view(template_name="reactive/home.html"), name="reactive_home"),
    path("studio/", TemplateView.as_view(template_name="reactive/studio.html"), name="reactive_studio"),
    path("studio/health/", health, name="reactive_health"),
]
