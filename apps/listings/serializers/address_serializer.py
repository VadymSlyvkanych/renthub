from rest_framework import serializers

from apps.listings.models import Address


class AddressSerializer(serializers.ModelSerializer):
    federal_state_name = serializers.CharField(source="get_federal_state_display", read_only=True)

    class Meta:
        model = Address
        fields = [
            "federal_state",
            "federal_state_name",
            "city",
            "district",
            "street",
            "postal_code",
        ]
