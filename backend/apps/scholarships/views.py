"""
Views for Scholarship model.
"""

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection, transaction
from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from django_filters import rest_framework as django_filters
from rest_framework import viewsets, filters, permissions, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, OpenApiParameter

from apps.accounts.audit import record_security_event
from apps.common.models import Country
from apps.common.permissions import IsAdminUser
from apps.opportunities.models import OpportunitySourceRecord
from apps.students.views import get_student_profile
from .models import Scholarship
from .serializers import (
    AdminScholarshipSerializer,
    ScholarshipDetailSerializer,
    ScholarshipEvidenceReplacementSerializer,
    ScholarshipListSerializer,
)
from .services.matching import (
    evaluate_scholarship,
    get_current_scholarships,
    get_public_scholarships,
)
from .services.manual_source import (
    SCHOLARSHIP_EVIDENCE_FIELDS,
    create_manual_scholarship_source_record,
    replace_manual_scholarship_source_record,
    scholarship_evidence_snapshot,
)


class ScholarshipFilterSet(django_filters.FilterSet):
    country = django_filters.CharFilter(
        field_name='country',
        lookup_expr='icontains',
    )
    provider = django_filters.CharFilter(
        field_name='provider',
        lookup_expr='icontains',
    )
    field = django_filters.CharFilter(method='filter_field')
    english_test = django_filters.CharFilter(method='filter_english_test')
    closing_soon = django_filters.BooleanFilter(method='filter_closing_soon')
    newly_added = django_filters.BooleanFilter(method='filter_newly_added')
    open_to_international = django_filters.BooleanFilter(
        method='filter_open_to_international',
    )
    has_application_fee = django_filters.BooleanFilter(
        method='filter_has_application_fee',
    )
    no_english_test = django_filters.BooleanFilter(
        method='filter_no_english_test',
    )
    deadline_after = django_filters.DateFilter(
        field_name='application_deadline',
        lookup_expr='gte',
    )
    deadline_before = django_filters.DateFilter(
        field_name='application_deadline',
        lookup_expr='lte',
    )
    minimum_gpa_at_most = django_filters.NumberFilter(
        method='filter_minimum_gpa_at_most',
    )
    minimum_stipend = django_filters.NumberFilter(
        field_name='monthly_stipend_amount',
        lookup_expr='gte',
    )
    minimum_tuition_coverage = django_filters.NumberFilter(
        field_name='tuition_coverage_percent',
        lookup_expr='gte',
    )
    eligible_age = django_filters.NumberFilter(method='filter_eligible_age')
    student_experience_years = django_filters.NumberFilter(
        method='filter_student_experience_years',
    )

    class Meta:
        model = Scholarship
        fields = (
            'type',
            'level',
            'program_type',
            'provider_type',
            'funding_type',
            'status',
            'is_featured',
            'accommodation_provided',
            'travel_support',
            'health_insurance',
        )

    def filter_field(self, queryset, name, value):
        needle = value.strip().casefold()
        if not needle:
            return queryset

        matching_ids = [
            scholarship.pk
            for scholarship in queryset.only('pk', 'fields')
            if isinstance(scholarship.fields, list)
            and any(
                isinstance(field_name, str)
                and field_name.strip().casefold() == needle
                for field_name in scholarship.fields
            )
        ]
        return queryset.filter(pk__in=matching_ids)

    def filter_english_test(self, queryset, name, value):
        test = value.strip().upper()
        if not test:
            return queryset

        matching_ids = [
            scholarship.pk
            for scholarship in queryset.only('pk', 'required_english_tests')
            if isinstance(scholarship.required_english_tests, list)
            and test in {
                item.upper()
                for item in scholarship.required_english_tests
                if isinstance(item, str)
            }
        ]
        return queryset.filter(pk__in=matching_ids)

    def filter_closing_soon(self, queryset, name, value):
        today = timezone.localdate()
        closing_date = today + timedelta(days=30)
        if value:
            return queryset.filter(
                application_deadline__gte=today,
                application_deadline__lte=closing_date,
            )
        return queryset.exclude(
            application_deadline__gte=today,
            application_deadline__lte=closing_date,
        )

    def filter_newly_added(self, queryset, name, value):
        recent_date = timezone.now() - timedelta(days=30)
        if value:
            return queryset.filter(created_at__gte=recent_date)
        return queryset.filter(created_at__lt=recent_date)

    def filter_open_to_international(self, queryset, name, value):
        if value:
            return queryset.filter(nationality_eligibility='ALL')
        return queryset.exclude(nationality_eligibility='ALL')

    def filter_has_application_fee(self, queryset, name, value):
        if value:
            return queryset.filter(application_fee__gt=0)
        return queryset.filter(application_fee=0)

    def filter_no_english_test(self, queryset, name, value):
        if value:
            return queryset.filter(required_english_tests=[])
        return queryset.exclude(required_english_tests=[])

    def filter_minimum_gpa_at_most(self, queryset, name, value):
        return queryset.filter(
            Q(required_gpa__isnull=True) | Q(required_gpa__lte=value)
        )

    def filter_eligible_age(self, queryset, name, value):
        return queryset.filter(
            Q(minimum_age__isnull=True) | Q(minimum_age__lte=value),
            Q(maximum_age__isnull=True) | Q(maximum_age__gte=value),
        )

    def filter_student_experience_years(self, queryset, name, value):
        return queryset.filter(
            Q(minimum_work_experience_years__isnull=True)
            | Q(minimum_work_experience_years__lte=value)
        )


class PublicApiRateThrottle(AnonRateThrottle):
    """Rate throttle for public API endpoints."""
    scope = 'public_api'


class ScholarshipViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for listing and retrieving scholarships.

    Filtering options:
    - country: Filter by country
    - type: Filter by scholarship type
    - level: Filter by education level
    - status: Filter by status
    - featured: Filter featured scholarships
    - search: Search in name, provider, description
    """

    permission_classes = [permissions.AllowAny]
    throttle_classes = [PublicApiRateThrottle]

    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    filterset_class = ScholarshipFilterSet

    search_fields = [
        'name',
        'provider',
        'description',
        'country',
    ]

    ordering_fields = [
        'application_deadline',
        'created_at',
        'view_count',
        'amount',
        'monthly_stipend_amount',
        'tuition_coverage_percent',
    ]

    ordering = ['-is_featured', 'application_deadline']
    lookup_field = 'slug'

    def get_queryset(self):
        queryset = get_public_scholarships()
        
        # Handle nationality filtering
        nationality = self.request.query_params.get('nationality')
        if nationality:
            # Validate nationality code format (must be 2-letter ISO code)
            if len(nationality) != 2 or not nationality.isalpha():
                return queryset.none()  # Will trigger 400 in list()
            
            # Check if the country code exists and is active
            nationality_upper = nationality.upper()
            if not Country.objects.filter(code=nationality_upper, is_active=True).exists():
                return queryset.none()  # Will trigger 400 in list()

            if connection.vendor == 'postgresql':
                queryset = queryset.filter(
                    Q(nationality_eligibility='ALL') |
                    Q(
                        nationality_eligibility='SPECIFIC',
                        target_countries__contains=[nationality_upper],
                    )
                ).exclude(
                    excluded_countries__contains=[nationality_upper]
                )
            else:
                matching_ids = []
                for scholarship in queryset.only(
                    'pk',
                    'nationality_eligibility',
                    'target_countries',
                    'excluded_countries',
                ):
                    target_countries = scholarship.target_countries
                    excluded_countries = scholarship.excluded_countries
                    if not isinstance(target_countries, list):
                        target_countries = []
                    if not isinstance(excluded_countries, list):
                        excluded_countries = []

                    eligible = (
                        scholarship.nationality_eligibility == 'ALL'
                        or (
                            scholarship.nationality_eligibility == 'SPECIFIC'
                            and nationality_upper in target_countries
                        )
                    )
                    if eligible and nationality_upper not in excluded_countries:
                        matching_ids.append(scholarship.pk)
                queryset = queryset.filter(pk__in=matching_ids)
        
        return queryset

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ScholarshipDetailSerializer
        return ScholarshipListSerializer

    @extend_schema(
        tags=['Scholarships'],
        summary='Get scholarship details',
        description='Retrieve detailed information about a specific published scholarship.',
    )
    def retrieve(self, request, *args, **kwargs):
        """Increment view count when a scholarship is viewed."""
        instance = self.get_object()
        instance.increment_view_count()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @extend_schema(
        tags=['Scholarships'],
        summary='List scholarships',
        description='Get list of scholarships with filtering and search capabilities.',
        parameters=[
            OpenApiParameter(
                name='country',
                description='Filter by country',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='type',
                description='Filter by scholarship type',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='level',
                description='Filter by education level',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='status',
                description='Filter by status (OPEN, UPCOMING, CLOSED)',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='is_featured',
                description='Filter featured scholarships',
                required=False,
                type=bool,
            ),
            OpenApiParameter(
                name='funding_type',
                description='Filter by fully funded, partially funded, tuition, or stipend support.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='provider_type',
                description='Filter by provider category.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='program_type',
                description='Filter by scholarship or study program category.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='field',
                description='Exact eligible field of study.',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='open_to_international',
                description='When true, include records confirmed open to all nationalities.',
                required=False,
                type=bool,
            ),
            OpenApiParameter(
                name='closing_soon',
                description='When true, include deadlines within the next 30 days.',
                required=False,
                type=bool,
            ),
            OpenApiParameter(
                name='nationality',
                description='Filter by student nationality (2-letter ISO country code, e.g., ET, US)',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='search',
                description='Search in name, provider, description',
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name='ordering',
                description='Order by application_deadline, created_at, or view_count',
                required=False,
                type=str,
            ),
        ],
    )
    def list(self, request, *args, **kwargs):
        # Validate nationality parameter if provided
        nationality = request.query_params.get('nationality')
        if nationality:
            # Must be exactly 2 letters
            if len(nationality) != 2 or not nationality.isalpha():
                return Response(
                    {'detail': 'Invalid nationality code. Must be a 2-letter ISO country code (e.g., ET, US).'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Must exist in our database as an active country
            nationality_upper = nationality.upper()
            if not Country.objects.filter(code=nationality_upper, is_active=True).exists():
                return Response(
                    {'detail': f'Unknown or inactive country code: {nationality_upper}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        return super().list(request, *args, **kwargs)


class AdminScholarshipViewSet(viewsets.ModelViewSet):
    """Protected scholarship management with source-evidence publication gates."""

    serializer_class = AdminScholarshipSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = (
        'country',
        'type',
        'level',
        'program_type',
        'provider_type',
        'funding_type',
        'status',
        'is_published',
        'is_featured',
    )
    search_fields = ('name', 'provider', 'country', 'description')
    ordering_fields = ('application_deadline', 'created_at', 'view_count')
    ordering = ('application_deadline', '-created_at')
    lookup_field = 'slug'
    http_method_names = ('get', 'post', 'patch', 'put', 'head', 'options')

    def get_queryset(self):
        return Scholarship.objects.select_related(
            'country_reference',
        ).prefetch_related(
            'source_records__source',
            'source_records__verified_by',
        )

    @transaction.atomic
    def perform_create(self, serializer):
        source_url = serializer.validated_data['source_url']
        scholarship = serializer.save()
        _, error = create_manual_scholarship_source_record(
            scholarship,
            source_url,
        )
        if error:
            raise ValidationError({'source_url': error})

        record_security_event(
            'ADMIN_SCHOLARSHIP_CREATED',
            actor=self.request.user,
            details={
                'object_type': 'scholarship',
                'object_id': str(scholarship.pk),
                'name': scholarship.name,
                'status': scholarship.status,
                'is_published': scholarship.is_published,
            },
        )

    @transaction.atomic
    def perform_update(self, serializer):
        instance = serializer.instance
        previous_facts = scholarship_evidence_snapshot(instance)
        changed_evidence_fields = [
            field
            for field in SCHOLARSHIP_EVIDENCE_FIELDS
            if field in serializer.validated_data
            and getattr(instance, field) != serializer.validated_data[field]
        ]
        invalidated_records = []
        if changed_evidence_fields:
            if instance.is_published:
                instance.is_published = False
                instance.save(update_fields=('is_published', 'updated_at'))

            records = instance.source_records.select_for_update().filter(
                verification_status='VERIFIED',
            )
            for record in records:
                invalidated_records.append({
                    'id': str(record.pk),
                    'official_source_url': record.official_source_url,
                    'official_application_url': record.official_application_url,
                    'verification_status': record.verification_status,
                    'verified_at': (
                        record.verified_at.isoformat()
                        if record.verified_at
                        else None
                    ),
                    'verified_by_id': (
                        str(record.verified_by_id)
                        if record.verified_by_id
                        else None
                    ),
                })
                record.verification_status = 'NEEDS_REVIEW'
                record.verified_at = None
                record.verified_by = None
                record.save()

        try:
            scholarship = serializer.save()
        except DjangoValidationError as error:
            detail = error.message_dict if hasattr(error, 'message_dict') else error.messages
            raise ValidationError(detail) from error

        record_security_event(
            'ADMIN_SCHOLARSHIP_UPDATED',
            actor=self.request.user,
            details={
                'object_type': 'scholarship',
                'object_id': str(scholarship.pk),
                'name': scholarship.name,
                'changed_fields': sorted(serializer.validated_data.keys()),
                'evidence_invalidated': bool(changed_evidence_fields),
                'evidence_changed_fields': changed_evidence_fields,
                'previous_evidence_facts': previous_facts if changed_evidence_fields else {},
                'current_evidence_facts': (
                    scholarship_evidence_snapshot(scholarship)
                    if changed_evidence_fields
                    else {}
                ),
                'invalidated_source_records': invalidated_records,
            },
        )

    @action(detail=True, methods=('post',), url_path='replace-evidence')
    @transaction.atomic
    def replace_evidence(self, request, slug=None):
        scholarship = Scholarship.objects.select_for_update().get(
            pk=self.get_object().pk,
        )
        serializer = ScholarshipEvidenceReplacementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        source_url = serializer.validated_data['source_url']

        if scholarship.is_published:
            scholarship.is_published = False
            scholarship.save(update_fields=('is_published', 'updated_at'))

        record, before, error = replace_manual_scholarship_source_record(
            scholarship,
            source_url,
        )
        if error:
            raise ValidationError({'source_url': error})

        record_security_event(
            'ADMIN_SCHOLARSHIP_EVIDENCE_REPLACED',
            actor=request.user,
            details={
                'object_type': 'scholarship',
                'object_id': str(scholarship.pk),
                'source_record_id': str(record.pk),
                'before': before or {},
                'after': {
                    'source_id': str(record.source_id),
                    'official_source_url': record.official_source_url,
                    'official_application_url': record.official_application_url,
                    'source_payload': record.source_payload,
                    'content_hash': record.content_hash,
                    'verification_status': record.verification_status,
                },
            },
        )
        return Response(self.get_serializer(scholarship).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def publish(self, request, slug=None):
        scholarship = self.get_object()
        scholarship.is_published = True
        try:
            scholarship.save(
                update_fields=('is_published', 'published_at', 'updated_at'),
            )
        except DjangoValidationError as error:
            detail = error.message_dict if hasattr(error, 'message_dict') else error.messages
            raise ValidationError(detail) from error

        record_security_event(
            'ADMIN_SCHOLARSHIP_PUBLISHED',
            actor=request.user,
            details={
                'object_type': 'scholarship',
                'object_id': str(scholarship.pk),
                'name': scholarship.name,
            },
        )
        return Response(self.get_serializer(scholarship).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def reject(self, request, slug=None):
        scholarship = self.get_object()
        scholarship.is_published = False
        scholarship.status = 'CLOSED'
        scholarship.save(update_fields=('is_published', 'status', 'updated_at'))

        source_records = scholarship.source_records.select_related(
            'source',
            'verified_by',
        ).exclude(verification_status='REJECTED')
        rejected_records = 0
        for record in source_records:
            record.verification_status = 'REJECTED'
            record.verified_at = None
            record.verified_by = None
            record.save()
            rejected_records += 1

        record_security_event(
            'ADMIN_SCHOLARSHIP_REJECTED',
            actor=request.user,
            details={
                'object_type': 'scholarship',
                'object_id': str(scholarship.pk),
                'name': scholarship.name,
                'source_records_rejected': rejected_records,
            },
        )
        return Response(self.get_serializer(scholarship).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def archive(self, request, slug=None):
        scholarship = self.get_object()
        scholarship.is_published = False
        scholarship.status = 'ARCHIVED'
        scholarship.save(update_fields=('is_published', 'status', 'updated_at'))
        record_security_event(
            'ADMIN_SCHOLARSHIP_ARCHIVED',
            actor=request.user,
            details={
                'object_type': 'scholarship',
                'object_id': str(scholarship.pk),
                'name': scholarship.name,
            },
        )
        return Response(self.get_serializer(scholarship).data)


class LocalScholarshipSourcePreviewView(APIView):
    """Expose pending scholarship source records to the local UI preview only."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(exclude=True)
    def get(self, request, *args, **kwargs):
        if (
            not settings.DEBUG
            or not getattr(settings, 'LOCAL_SCHOLARSHIP_PREVIEW_ENABLED', False)
            or request.META.get('REMOTE_ADDR') not in ('127.0.0.1', '::1')
        ):
            raise Http404

        pending_records = OpportunitySourceRecord.objects.filter(
            source__is_active=True,
            source__collection_config__target='scholarship',
            verification_status__in=('DISCOVERED', 'NEEDS_REVIEW'),
            source_status='AVAILABLE',
            scholarship__isnull=True,
            opportunity__isnull=True,
        )
        total_count = pending_records.count()
        records = pending_records.select_related('source').order_by(
            'source__name',
            'source_title',
        )[:100]

        response = Response({
            'count': total_count,
            'results': [
                {
                    'id': str(record.pk),
                    'title': record.source_title,
                    'source_name': record.source.name,
                    'organization': record.source.organization,
                    'record_kind': record.record_kind,
                    'verification_status': record.verification_status,
                    'deadline': (
                        record.normalized_deadline.isoformat()
                        if record.normalized_deadline
                        else None
                    ),
                }
                for record in records
            ],
        })
        response['Cache-Control'] = 'no-store'
        return response


class EligibleScholarshipsView(APIView):
    """Return current scholarships with personalized eligibility results."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [UserRateThrottle]

    @extend_schema(
        summary="Get scholarships matched to the current student",
        description=(
            "Evaluates structured nationality, degree level, GPA, and "
            "field-of-study requirements. Missing or unconfirmed information "
            "is reported separately."
        ),
        responses={200: dict},
    )
    def get(self, request, *args, **kwargs):
        profile = get_student_profile(request.user)
        scholarships = get_current_scholarships()
        results = []
        for scholarship in scholarships:
            match = evaluate_scholarship(profile, scholarship)
            scholarship_data = ScholarshipDetailSerializer(
                scholarship,
                context={"request": request},
            ).data
            results.append({
                "scholarship": scholarship_data,
                "match": match,
            })
        return Response({
            "count": len(results),
            "results": results,
        })