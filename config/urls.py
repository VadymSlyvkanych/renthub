from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.frontend import frontend

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.urls")),
    # OpenAPI schema + Swagger UI
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # PWA demo client: the page at "/", its files under /app/
    path("", frontend, name="frontend"),
    path("app/", RedirectView.as_view(url="/", permanent=False)),  # old address, installed PWAs
    re_path(r"^app/(?P<path>.+)$", frontend),
]
# Uploaded photos in development (static() adds nothing when DEBUG=False).
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# JSON instead of HTML for unknown /api/ URLs (active when DEBUG=False).
handler404 = "apps.common.errors.views.not_found"
handler500 = "apps.common.errors.views.internal_error"
