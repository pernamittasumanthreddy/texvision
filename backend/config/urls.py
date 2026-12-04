"""Root URL configuration for TexVision AI."""

from __future__ import annotations

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def health_check(_request):
    """Lightweight readiness/health check endpoint."""
    return JsonResponse({"status": "ok", "service": "TexVision AI Backend"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    # OpenAPI / Swagger
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    # Core APIs
    path("api/auth/", include("apps.authentication.urls")),
    path("api/users/", include("apps.users.urls")),
    path("api/inspections/", include("apps.inspections.urls")),
    path("api/detection/", include("apps.detection.urls")),
    path("api/analytics/", include("apps.analytics.urls")),
    path("api/datasets/", include("apps.datasets.urls")),
    path("api/models/", include("apps.ml_models.urls")),
    path("api/reports/", include("apps.reports.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
