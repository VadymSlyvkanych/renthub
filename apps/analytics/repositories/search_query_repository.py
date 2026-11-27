from django.db.models import Count, QuerySet

from apps.analytics.models import SearchQuery
from apps.users.models import User


class SearchQueryRepository:
    def create(self, query: str, user: User | None) -> SearchQuery:
        return SearchQuery.objects.create(query=query, user=user)

    def popular(self) -> QuerySet:
        """[{"query": ..., "count": ...}], most frequent first, then alphabetically."""
        return (
            SearchQuery.objects.order_by()
            .values("query")
            .annotate(count=Count("id"))
            .order_by("-count", "query")
        )

    def by_user(self, user: User) -> QuerySet[SearchQuery]:
        return SearchQuery.objects.filter(user=user)
