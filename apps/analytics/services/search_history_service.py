from django.contrib.auth.models import AnonymousUser
from django.db.models import QuerySet

from apps.analytics.models import SearchQuery
from apps.analytics.repositories import SearchQueryRepository
from apps.users.models import User


class SearchHistoryService:
    """ТЗ: search keywords are stored in a separate table; popular ones come first."""

    def __init__(self, repository: SearchQueryRepository | None = None) -> None:
        self.repository = repository or SearchQueryRepository()

    @staticmethod
    def normalize(query: str) -> str:
        return " ".join(query.lower().split())

    def record(self, query: str, user: User | AnonymousUser) -> None:
        normalized = self.normalize(query)
        if normalized:
            self.repository.create(normalized, user if user.is_authenticated else None)

    def popular(self) -> QuerySet:
        return self.repository.popular()

    def history_of(self, user: User) -> QuerySet[SearchQuery]:
        return self.repository.by_user(user)
