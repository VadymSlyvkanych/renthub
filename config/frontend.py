"""Serves the PWA demo client (frontend/) at /app/ from the same origin as the API,
so no CORS setup is needed and it works the same locally, in Docker and on AWS."""

import mimetypes

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.views.static import serve

mimetypes.add_type("application/manifest+json", ".webmanifest")

FRONTEND_DIR = settings.BASE_DIR / "frontend"


def frontend(request: HttpRequest, path: str = "") -> HttpResponse:
    # serve() normalizes the path and refuses to leave FRONTEND_DIR.
    response = serve(request, path or "index.html", document_root=FRONTEND_DIR)
    # Always revalidate with the server (cheap 304 via Last-Modified when unchanged),
    # otherwise the browser may keep an old app.js/styles.css after an update.
    response["Cache-Control"] = "no-cache"
    return response
