from rest_framework import serializers


class UsernameSuggestionQuerySerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class UsernameSuggestionSerializer(serializers.Serializer):
    username = serializers.CharField()
