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


@pytest.mark.django_db
def test_every_operation_has_its_own_description(client):
    """Swagger must not fall back to a controller docstring that describes
    several methods at once: each operation sets description= itself."""
    schema = client.get("/api/schema/", HTTP_ACCEPT="application/json").json()
    methods = {"get", "post", "put", "patch", "delete"}
    missing = [
        f"{method.upper()} {path}"
        for path, operations in schema["paths"].items()
        for method, operation in operations.items()
        if method in methods and not operation.get("description")
    ]
    assert missing == []
