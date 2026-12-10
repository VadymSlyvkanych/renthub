from typing import Any

from django.db.models import Q, QuerySet

from apps.listings.choices import FederalState
from apps.listings.constants import filter_constants as params
from apps.listings.models import Listing


class ListingFilter:
    """Applies search, filters and ordering to a listing queryset.

    Receives parameters already validated by ListingFilterSerializer.
    """

    def apply(self, queryset: QuerySet[Listing], filters: dict[str, Any]) -> QuerySet[Listing]:
        queryset = self._search(queryset, filters.get(params.SEARCH, ""))
        queryset = self._range(queryset, "price", filters, params.PRICE_MIN, params.PRICE_MAX)
        queryset = self._range(queryset, "rooms", filters, params.ROOMS_MIN, params.ROOMS_MAX)
        queryset = self._location(queryset, filters.get(params.LOCATION, ""))
        queryset = self._property_type(queryset, filters.get(params.PROPERTY_TYPE, []))
        queryset = self._federal_state(queryset, filters.get(params.FEDERAL_STATE, []))
        return self._ordering(queryset, filters.get(params.ORDERING, params.DEFAULT_ORDERING))

    def _search(self, queryset: QuerySet[Listing], search: str) -> QuerySet[Listing]:
        """One search box for words and places: every word must appear in the
        title, the description, the city, the district or a federal state name
        ("balcony berlin", "garden Bayern"). State codes (BY) are not searched
        here: they would match ordinary words ("by"); use federal_state."""
        for word in search.split():
            match = (
                Q(title__icontains=word)
                | Q(description__icontains=word)
                | Q(address__city__icontains=word)
                | Q(address__district__icontains=word)
            )
            if len(word) >= params.SEARCH_STATE_NAME_MIN_LENGTH:
                match |= Q(address__federal_state__in=self._states_named(word))
            queryset = queryset.filter(match)
        return queryset

    @staticmethod
    def _states_named(word: str) -> list[str]:
        needle = word.casefold()
        return [code for code, name in FederalState.choices if needle in name.casefold()]

    def _range(
        self,
        queryset: QuerySet[Listing],
        field: str,
        filters: dict[str, Any],
        min_key: str,
        max_key: str,
    ) -> QuerySet[Listing]:
        if (low := filters.get(min_key)) is not None:
            queryset = queryset.filter(**{f"{field}__gte": low})
        if (high := filters.get(max_key)) is not None:
            queryset = queryset.filter(**{f"{field}__lte": high})
        return queryset

    def _location(self, queryset: QuerySet[Listing], location: str) -> QuerySet[Listing]:
        if not location:
            return queryset
        return queryset.filter(
            Q(address__city__icontains=location)
            | Q(address__district__icontains=location)
            | Q(address__federal_state__in=self._matching_federal_states(location))
        )

    @staticmethod
    def _matching_federal_states(location: str) -> list[str]:
        """Federal states are stored as codes (BY); match by code or by name (Bayern)."""
        needle = location.casefold()
        return [
            code
            for code, name in FederalState.choices
            if needle == code.casefold() or needle in name.casefold()
        ]

    def _property_type(
        self, queryset: QuerySet[Listing], property_types: list[str]
    ) -> QuerySet[Listing]:
        if property_types:
            queryset = queryset.filter(property_type__in=property_types)
        return queryset

    def _federal_state(self, queryset: QuerySet[Listing], codes: list[str]) -> QuerySet[Listing]:
        if codes:
            queryset = queryset.filter(address__federal_state__in=codes)
        return queryset

    def _ordering(self, queryset: QuerySet[Listing], ordering: str) -> QuerySet[Listing]:
        # id as a tie-breaker keeps pagination stable for equal prices/dates.
        # Same direction as the main key: then an index like (is_active, price)
        # returns rows already in order (mixed ASC/DESC forces MySQL to re-sort).
        tie_breaker = "-id" if ordering.startswith("-") else "id"
        return queryset.order_by(ordering, tie_breaker)
