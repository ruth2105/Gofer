
"""
Serializers for Scholarship model.
Supports global scholarship eligibility and country validation.
"""

from rest_framework import serializers
from django.db.models import Q
from django.utils import timezone

from apps.common.models import Country
from apps.opportunities.serializers import OpportunitySourceRecordSerializer
from .models import Scholarship


class ScholarshipCountryValidationMixin:
    """Shared validation for scholarship nationality country codes."""

    def validate_country_codes(self, value, field_name):
        if not isinstance(value, list):
            raise serializers.ValidationError(
                f'{field_name} must be a list of ISO alpha-2 country codes.'
            )

        normalized_codes = []
        seen_codes = set()

        for code in value:
            if not isinstance(code, str):
                raise serializers.ValidationError(
                    f'Every item in {field_name} must be a country code.'
                )

            code = code.strip().upper()

            if len(code) != 2 or not code.isalpha():
                raise serializers.ValidationError(
                    f'"{code}" is not a valid two-letter country code.'
                )

            if code in seen_codes:
                raise serializers.ValidationError(
                    f'Duplicate country code "{code}" in {field_name}.'
                )

            seen_codes.add(code)
            normalized_codes.append(code)

        if normalized_codes:
            active_codes = set(
                Country.objects.filter(
                    code__in=normalized_codes,
                    is_active=True,
                ).values_list('code', flat=True)
            )

            invalid_codes = [
                code for code in normalized_codes
                if code not in active_codes
            ]

            if invalid_codes:
                raise serializers.ValidationError(
                    f'Unknown or inactive country codes in {field_name}: '
                    f'{", ".join(invalid_codes)}.'
                )

        return normalized_codes

    def validate_target_countries(self, value):
        return self.validate_country_codes(
            value,
            'target_countries',
        )

    def validate_excluded_countries(self, value):
        return self.validate_country_codes(
            value,
            'excluded_countries',
        )

    def validate_eligible_residence_countries(self, value):
        return self.validate_country_codes(
            value,
            'eligible_residence_countries',
        )

    def validate_excluded_residence_countries(self, value):
        return self.validate_country_codes(
            value,
            'excluded_residence_countries',
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        instance = getattr(self, 'instance', None)

        eligibility = attrs.get(
            'nationality_eligibility',
            getattr(instance, 'nationality_eligibility', 'NOT_CONFIRMED'),
        )

        target_countries = attrs.get(
            'target_countries',
            getattr(instance, 'target_countries', []),
        )

        excluded_countries = attrs.get(
            'excluded_countries',
            getattr(instance, 'excluded_countries', []),
        )

        if eligibility == 'SPECIFIC' and not target_countries:
            raise serializers.ValidationError({
                'target_countries': (
                    'At least one eligible nationality is required '
                    'when eligibility is SPECIFIC.'
                )
            })

        conflicting_codes = (
            set(target_countries) & set(excluded_countries)
        )

        if conflicting_codes:
            raise serializers.ValidationError({
                'excluded_countries': (
                    'A country cannot be both eligible and excluded: '
                    f'{", ".join(sorted(conflicting_codes))}.'
                )
            })

        residence_eligibility = attrs.get(
            'residence_eligibility',
            getattr(instance, 'residence_eligibility', 'NOT_CONFIRMED'),
        )
        eligible_residence_countries = attrs.get(
            'eligible_residence_countries',
            getattr(instance, 'eligible_residence_countries', []),
        )
        excluded_residence_countries = attrs.get(
            'excluded_residence_countries',
            getattr(instance, 'excluded_residence_countries', []),
        )
        if residence_eligibility == 'SPECIFIC' and not eligible_residence_countries:
            raise serializers.ValidationError({
                'eligible_residence_countries': (
                    'At least one residence country is required '
                    'when residence eligibility is SPECIFIC.'
                )
            })
        residence_conflicts = (
            set(eligible_residence_countries)
            & set(excluded_residence_countries)
        )
        if residence_conflicts:
            raise serializers.ValidationError({
                'excluded_residence_countries': (
                    'A country cannot be both eligible and excluded for residence: '
                    f'{", ".join(sorted(residence_conflicts))}.'
                )
            })

        return attrs


class ScholarshipListSerializer(serializers.ModelSerializer):
    """Serializer for scholarship list view."""

    days_until_deadline = serializers.IntegerField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = Scholarship
        fields = (
            'id',
            'name',
            'slug',
            'short_description',
            'provider',
            'country',
            'country_reference',
            'website_url',
            'application_url',
            'type',
            'level',
            'program_type',
            'provider_type',
            'funding_type',
            'amount',
            'amount_type',
            'tuition_coverage_percent',
            'monthly_stipend_amount',
            'stipend_currency',
            'accommodation_provided',
            'travel_support',
            'health_insurance',
            'application_fee',
            'application_fee_currency',
            'required_gpa',
            'fields',
            'required_skills',
            'required_english_tests',
            'minimum_work_experience_years',
            'minimum_age',
            'maximum_age',
            'application_deadline',
            'application_open_date',
            'study_start_date',
            'duration',
            'days_until_deadline',
            'status',
            'nationality_eligibility',
            'residence_eligibility',
            'eligible_residence_countries',
            'excluded_residence_countries',
            'is_featured',
            'is_popular',
            'is_open',
        )


class ScholarshipDetailSerializer(
    ScholarshipCountryValidationMixin,
    serializers.ModelSerializer,
):
    """Serializer for scholarship detail view."""

    days_until_deadline = serializers.IntegerField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    verified_sources = serializers.SerializerMethodField()

    class Meta:
        model = Scholarship
        fields = (
            'id',
            'name',
            'slug',
            'description',
            'short_description',
            'provider',
            'provider_logo',
            'country',
            'country_reference',
            'type',
            'level',
            'program_type',
            'provider_type',
            'funding_type',
            'amount',
            'amount_type',
            'tuition_coverage_percent',
            'monthly_stipend_amount',
            'stipend_currency',
            'accommodation_provided',
            'travel_support',
            'health_insurance',
            'application_fee',
            'application_fee_currency',
            'eligibility',
            'required_gpa',
            'required_skills',
            'minimum_work_experience_years',
            'minimum_age',
            'maximum_age',
            'required_english_tests',
            'english_score_requirements',
            'fields',
            'target_countries',
            'nationality_eligibility',
            'excluded_countries',
            'residence_eligibility',
            'eligible_residence_countries',
            'excluded_residence_countries',
            'application_open_date',
            'application_deadline',
            'study_start_date',
            'duration',
            'application_url',
            'documents_required',
            'status',
            'is_featured',
            'is_popular',
            'benefits',
            'website_url',
            'days_until_deadline',
            'is_open',
            'verified_sources',
        )

        read_only_fields = (
            'id',
            'slug',
            'days_until_deadline',
            'is_open',
        )

    def get_verified_sources(self, scholarship):
        records = scholarship.source_records.filter(
            verification_status='VERIFIED',
            source_status='AVAILABLE',
            verified_at__isnull=False,
            verified_by__role__in=('ADMIN', 'SUPERADMIN'),
            source__is_active=True,
            normalized_deadline=scholarship.application_deadline,
        ).filter(
            Q(normalized_deadline__isnull=True)
            | Q(normalized_deadline__gte=timezone.localdate())
        ).filter(
            Q(official_application_url=scholarship.application_url)
            | Q(official_source_url=scholarship.application_url)
            | Q(official_source_url=scholarship.website_url)
        ).select_related('source')
        return [
            {
                'url': record.official_source_url,
                'organization': record.source.organization,
                'verified_at': record.verified_at,
                'verified_by': 'Gofer Scholar administrator',
            }
            for record in records
        ]


class AdminScholarshipSerializer(ScholarshipDetailSerializer):
    """Full scholarship representation for authenticated administrators."""

    is_published = serializers.BooleanField(read_only=True)
    published_at = serializers.DateTimeField(read_only=True)
    view_count = serializers.IntegerField(read_only=True)
    application_count = serializers.IntegerField(read_only=True)
    success_rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        read_only=True,
    )
    contact_email = serializers.EmailField(required=False, allow_blank=True)
    source_url = serializers.URLField(write_only=True, required=False)
    source_records = OpportunitySourceRecordSerializer(many=True, read_only=True)

    class Meta(ScholarshipDetailSerializer.Meta):
        fields = (
            *ScholarshipDetailSerializer.Meta.fields,
            'is_published',
            'published_at',
            'view_count',
            'application_count',
            'success_rate',
            'contact_email',
            'created_at',
            'updated_at',
            'source_records',
            'source_url',
        )
        read_only_fields = (
            *ScholarshipDetailSerializer.Meta.read_only_fields,
            'is_published',
            'published_at',
            'view_count',
            'application_count',
            'success_rate',
            'created_at',
            'updated_at',
            'source_records',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance is not None:
            self.fields['source_url'].read_only = True

    def validate(self, attrs):
        attrs = super().validate(attrs)
        source_url = attrs.get('source_url')

        if self.instance is None:
            if not source_url:
                raise serializers.ValidationError({
                    'source_url': 'An official source URL is required.'
                })

            if not attrs.get('application_url') and not attrs.get('website_url'):
                attrs['website_url'] = source_url
            elif (
                not attrs.get('application_url')
                and attrs.get('website_url', '').rstrip('/')
                != source_url.rstrip('/')
            ):
                raise serializers.ValidationError({
                    'source_url': (
                        'Without an application URL, the official source page '
                        'must match the scholarship website URL.'
                    )
                })

        return attrs

    def create(self, validated_data):
        validated_data.pop('source_url', None)
        return super().create(validated_data)


class ScholarshipEvidenceReplacementSerializer(serializers.Serializer):
    source_url = serializers.URLField()
