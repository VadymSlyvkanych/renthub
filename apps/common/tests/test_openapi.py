import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_schema_is_valid_without_warnings(tmp_path):
    """Fails if an endpoint is missing from the docs or described inconsistently."""
    call_command(
        "spectacular", "--validate", "--fail-on-warn", "--file", str(tmp_path / "schema.yml")
    )


@pytest.mark.django_db
@pytest.mark.parametrize("url", ["/api/schema/", "/api/docs/"])
def test_docs_are_served(client, url):
    assert client.get(url).status_code == 200
