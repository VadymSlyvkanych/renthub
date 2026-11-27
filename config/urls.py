from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.urls")),
]

# JSON instead of HTML for unknown /api/ URLs (active when DEBUG=False).
handler404 = "apps.common.errors.views.not_found"
handler500 = "apps.common.errors.views.internal_error"
