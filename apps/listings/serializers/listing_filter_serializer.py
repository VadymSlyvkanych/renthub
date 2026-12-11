from typing import Any

from django.http import QueryDict
from rest_framework import serializers

from apps.listings.choices import FederalState, PropertyType
from apps.listings.constants import filter_constants as params
from apps.listings.constants.listing_constants import (
    MAX_ROOMS,
    MIN_ROOMS,
    PRICE_DECIMAL_PLACES,
    PRICE_MAX_DIGITS,
)


class ListingFilterSerializer(serializers.Serializer):
    """Validates query parameters of the public listing search."""

    search = serializers.CharField(
        required=False, allow_blank=True, max_length=params.SEARCH_MAX_LENGTH
    )
    price_min = serializers.DecimalField(
        required=False,
        min_value=0,
        max_digits=PRICE_MAX_DIGITS,
        decimal_places=PRICE_DECIMAL_PLACES,
    )
    price_max = serializers.DecimalField(
        required=False,
        min_value=0,
        max_digits=PRICE_MAX_DIGITS,
        decimal_places=PRICE_DECIMAL_PLACES,
    )
    location = serializers.CharField(
        required=False, allow_blank=True, max_length=params.LOCATION_MAX_LENGTH
    )
    rooms_min = serializers.IntegerField(required=False, min_value=MIN_ROOMS, max_value=MAX_ROOMS)
    rooms_max = serializers.IntegerField(required=False, min_value=MIN_ROOMS, max_value=MAX_ROOMS)
    property_type = serializers.ListField(
        child=serializers.ChoiceField(choices=PropertyType.choices), required=False
    )
    # Exact filter by federal state codes (?federal_state=BY,BE), e.g. from a list.
    federal_state = serializers.ListField(
        child=serializers.ChoiceField(choices=FederalState.choices), required=False
    )
    ordering = serializers.ChoiceField(
        choices=params.ORDERING_CHOICES, required=False, default=params.DEFAULT_ORDERING
    )
    save_search = serializers.BooleanField(
        required=False,
        default=True,
        help_text="false: don't save the search phrase to the history",
    )

    @classmethod
    def from_query_params(cls, query_params: QueryDict) -> "ListingFilterSerializer":
        """Build the serializer from request.query_params.

        List parameters (property_type, federal_state) may be repeated
        (?property_type=A&property_type=B) or comma-separated (?property_type=A,B);
        both forms are merged.
        """
        data: dict[str, Any] = {
            key: value for key, value in query_params.items() if key not in params.LIST_PARAMS
        }
        for name in params.LIST_PARAMS:
            items = [
                item.strip()
                for raw in query_params.getlist(name)
                for item in raw.split(params.LIST_SEPARATOR)
                if item.strip()
            ]
            if items:
                data[name] = items
        return cls(data=data)

    def validate_search(self, value: str) -> str:
        return value.strip()

    def validate_location(self, value: str) -> str:
        return value.strip()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        errors = {}
        for low, high in (
            (params.PRICE_MIN, params.PRICE_MAX),
            (params.ROOMS_MIN, params.ROOMS_MAX),
        ):
            if low in attrs and high in attrs and attrs[low] > attrs[high]:
                errors[low] = f"Must be less than or equal to {high}."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
