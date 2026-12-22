"""
Serializers for University model.
"""

from rest_framework import serializers
from .models import University


class UniversityListSerializer(serializers.ModelSerializer):
    """Serializer for university list view."""
    
    international_student_percentage = serializers.FloatField(read_only=True)
    
    class Meta:
        model = University
        fields = (
            'id', 'name', 'slug', 'country', 'city', 'type',
            'world_ranking', 'total_students', 'international_students',
            'international_student_percentage', 'tuition_fee',
            'is_featured', 'is_partner'
        )


class UniversityDetailSerializer(serializers.ModelSerializer):
    """Serializer for university detail view."""
    
    international_student_percentage = serializers.FloatField(read_only=True)
    
    class Meta:
        model = University
        fields = (
            'id', 'name', 'slug', 'description', 'country', 'city', 'address',
            'type', 'founded_year', 'image', 'logo', 'world_ranking',
            'national_ranking', 'total_students', 'international_students',
            'international_student_percentage', 'acceptance_rate', 'programs',
            'popular_majors', 'tuition_fee', 'application_fee',
            'required_tests', 'minimum_gpa', 'website_url', 'is_featured',
            'is_partner',
        )
        read_only_fields = ('id', 'slug', 'international_student_percentage')


class AdminUniversitySerializer(UniversityDetailSerializer):
    """Full university representation for authenticated administrators."""

    is_active = serializers.BooleanField(required=False)
    admissions_email = serializers.EmailField(required=False, allow_blank=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    view_count = serializers.IntegerField(read_only=True)
    application_count = serializers.IntegerField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    class Meta(UniversityDetailSerializer.Meta):
        fields = (
            *UniversityDetailSerializer.Meta.fields,
            'admissions_email',
            'phone_number',
            'view_count',
            'application_count',
            'created_at',
            'updated_at',
            'is_active',
        )
        read_only_fields = (
            *UniversityDetailSerializer.Meta.read_only_fields,
            'view_count',
            'application_count',
            'created_at',
            'updated_at',
        )
