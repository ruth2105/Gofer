"""
Serializers for the public service catalogue.
"""

from rest_framework import serializers

from .models import Service


class AdminServiceSerializer(serializers.ModelSerializer):
    features = serializers.ListField(
        child=serializers.CharField(max_length=500),
        required=False,
    )

    class Meta:
        model = Service
        fields = (
            'id',
            'slug',
            'title',
            'description',
            'short_description',
            'category',
            'price',
            'currency',
            'duration',
            'features',
            'consultant',
            'is_active',
            'is_featured',
            'image',
            'view_count',
            'purchase_count',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'image',
            'view_count',
            'purchase_count',
            'created_at',
            'updated_at',
        )
        extra_kwargs = {'slug': {'required': False, 'allow_blank': True}}

    def validate_consultant(self, consultant):
        if consultant and (
            consultant.role != 'CONSULTANT'
            or (
                not consultant.is_active
                and (
                    not self.instance
                    or consultant.pk != self.instance.consultant_id
                )
            )
        ):
            raise serializers.ValidationError(
                'Choose an active consultant account for new assignments.'
            )
        return consultant

    def validate_currency(self, value):
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise serializers.ValidationError('Use a three-letter currency code.')
        return value


class ServiceSerializer(serializers.ModelSerializer):
    """Expose only active service catalogue data to public visitors."""

    class Meta:
        model = Service
        fields = (
            'id',
            'slug',
            'title',
            'description',
            'short_description',
            'category',
            'price',
            'currency',
            'duration',
            'features',
            'is_featured',
            'image',
        )
        read_only_fields = fields
