from drf_spectacular.openapi import AutoSchema as SpectacularAutoSchema


class AutoSchema(SpectacularAutoSchema):
    """Controller docstrings are notes for developers and often describe several
    methods at once (GET and POST of one URL). Swagger shows only the text given
    in @extend_schema(description=...), so each method has its own description."""

    def get_description(self) -> str:
        return ""
