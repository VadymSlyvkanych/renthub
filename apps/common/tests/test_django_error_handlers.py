import pytest
from rest_framework import status

from apps.common.constants import error_codes


@pytest.mark.parametrize("url", ["/api/v1/nope/", "/api/v1/listings/abc/", "/api/unknown"])
def test_unknown_api_url_returns_json_404(client, url):
    response = client.get(url)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response["Content-Type"] == "application/json"
    assert response.json() == {"error": error_codes.NOT_FOUND, "detail": "Endpoint not found."}


def test_non_api_url_keeps_html_404(client):
    response = client.get("/no-such-page/")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "text/html" in response["Content-Type"]
