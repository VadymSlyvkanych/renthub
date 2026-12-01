import json

import pytest


def test_old_app_address_redirects_to_root(client):
    response = client.get("/app/")

    assert response.status_code == 302
    assert response["Location"] == "/"


def test_app_is_served_at_root(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    assert response["Cache-Control"] == "no-cache"
    body = b"".join(response.streaming_content).decode()
    assert '<link rel="manifest" href="/app/manifest.webmanifest">' in body


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/app/js/app.js", "text/javascript"),
        ("/app/js/api.js", "text/javascript"),
        ("/app/css/styles.css", "text/css"),
        ("/app/sw.js", "text/javascript"),
        ("/app/icons/icon-192.png", "image/png"),
        ("/app/icons/icon-512.png", "image/png"),
        ("/app/manifest.webmanifest", "application/manifest+json"),
    ],
)
def test_assets_are_served(client, path, content_type):
    response = client.get(path)

    assert response.status_code == 200
    assert response["Content-Type"].startswith(content_type)
    assert response["Cache-Control"] == "no-cache"  # updates are picked up immediately


def test_manifest_is_installable(client):
    manifest = json.loads(b"".join(client.get("/app/manifest.webmanifest").streaming_content))

    assert manifest["start_url"] == "/"
    assert manifest["scope"] == "/"
    assert manifest["display"] == "standalone"
    assert {icon["sizes"] for icon in manifest["icons"]} >= {"192x192", "512x512"}


@pytest.mark.parametrize(
    "path",
    ["/app/../config/settings.py", "/app/%2e%2e/config/settings.py", "/app/../.env"],
)
def test_path_traversal_is_blocked(client, path):
    # Django rejects ".." as a suspicious file operation (400); nothing is served.
    response = client.get(path)

    assert response.status_code in (400, 404)
    assert b"SECRET_KEY" not in response.content


def test_unknown_asset_returns_404(client):
    assert client.get("/app/nope.js").status_code == 404


def test_service_worker_may_control_the_whole_site(client):
    response = client.get("/app/sw.js")

    assert response["Service-Worker-Allowed"] == "/"


def test_service_worker_handles_only_the_app_shell():
    """Scope is "/", so the worker must leave the API, admin, static and docs alone."""
    from django.conf import settings

    source = (settings.BASE_DIR / "frontend" / "sw.js").read_text()

    assert 'url.pathname === "/" || url.pathname.startsWith("/app/")' in source
