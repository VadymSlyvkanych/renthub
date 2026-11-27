from rest_framework import serializers

from apps.analytics.models import SearchQuery


class PopularSearchSerializer(serializers.Serializer):
    query = serializers.CharField()
    count = serializers.IntegerField()


class SearchQuerySerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchQuery
        fields = ["id", "query", "created_at"]
        read_only_fields = fields
