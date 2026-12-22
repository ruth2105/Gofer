import re
from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import TextField
from django.db.models.functions import Cast
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response

from apps.accounts.audit import record_security_event
from apps.common.permissions import IsAdminUser, IsStudent
from apps.scholarships.models import Scholarship
from apps.students.models import StudentProfile

from .models import (
    CollectionRun,
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
    TelegramAnnouncementDraft,
    TelegramSubmissionEvent,
)
from .querysets import public_opportunities
from .serializers import (
    CollectionRunSerializer,
    OpportunitySerializer,
    OpportunitySourceRecordSerializer,
    OpportunitySourceSerializer,
    TelegramSubmissionSerializer,
)
from .services.matching import match_opportunity
from .services.telegram_intake import (
    find_active_official_source,
    fingerprint,
    missing_information,
    process_submission,
)


class PublicApiRateThrottle(AnonRateThrottle):
    """Rate throttle for public API endpoints."""
    scope = 'public_api'


class OpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = OpportunitySerializer
    lookup_field = 'slug'
    throttle_classes = [PublicApiRateThrottle]
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = (
        'category',
        'country',
        'level',
        'status',
        'is_featured',
        'employment_type',
        'work_mode',
        'compensation_status',
    )
    search_fields = (
        'title',
        'organization',
        'description',
        'country',
        'location',
        'experience_requirement',
    )
    ordering_fields = (
        'application_deadline',
        'created_at',
        'compensation_amount',
    )
    ordering = ('application_deadline', '-created_at')
    http_method_names = ('get', 'post', 'patch', 'put', 'head', 'options')

    def get_permissions(self):
        if getattr(self, 'action', None) == 'for_you':
            return [permissions.IsAuthenticated(), IsStudent()]
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated(), IsAdminUser()]

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_admin:
            return Opportunity.objects.all().prefetch_related('source_records__source')
        return public_opportunities()

    def perform_create(self, serializer):
        opportunity = serializer.save()
        record_security_event(
            'ADMIN_OPPORTUNITY_CREATED',
            actor=self.request.user,
            details={
                'object_type': 'opportunity',
                'object_id': str(opportunity.pk),
                'title': opportunity.title,
                'status': opportunity.status,
                'is_published': opportunity.is_published,
            },
        )

    def perform_update(self, serializer):
        opportunity = serializer.instance
        before = {
            'status': opportunity.status,
            'is_published': opportunity.is_published,
        }
        updated = serializer.save()
        after = {
            'status': updated.status,
            'is_published': updated.is_published,
        }
        record_security_event(
            'ADMIN_OPPORTUNITY_UPDATED',
            actor=self.request.user,
            details={
                'object_type': 'opportunity',
                'object_id': str(updated.pk),
                'title': updated.title,
                'changed_fields': sorted(serializer.validated_data.keys()),
                'before': before,
                'after': after,
            },
        )

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        if self.request.user.is_authenticated and self.request.user.is_admin:
            source_id = self.request.query_params.get('source')
            if source_id:
                queryset = queryset.filter(source_records__source_id=source_id).distinct()

            verification_status = self.request.query_params.get('verification_status')
            if verification_status:
                valid_statuses = {
                    choice[0]
                    for choice in OpportunitySourceRecord.VERIFICATION_STATUS_CHOICES
                }
                verification_status = verification_status.upper()
                if verification_status not in valid_statuses:
                    raise ValidationError({
                        'verification_status': 'Choose a valid verification status.'
                    })
                queryset = queryset.filter(
                    source_records__verification_status=verification_status,
                ).distinct()

        education = self.request.query_params.get('education')
        if education:
            queryset = queryset.filter(level=education)

        funding = self.request.query_params.get('funding')
        if funding:
            allowed_funding_values = {
                choice[0] for choice in Opportunity.COMPENSATION_STATUS_CHOICES
            }
            funding = funding.strip().upper()
            if funding not in allowed_funding_values:
                raise ValidationError({
                    'funding': 'Use UNKNOWN, PAID, or UNPAID.'
                })
            queryset = queryset.filter(compensation_status=funding)

        nationality = self.request.query_params.get('nationality')
        if nationality is None:
            return queryset

        nationality = nationality.strip().upper()
        if not re.fullmatch(r'[A-Z]{2}', nationality):
            raise ValidationError({
                'nationality': 'Use a two-letter ISO country code.'
            })

        # A nationality match requires explicitly confirmed eligibility;
        # missing eligibility data is never interpreted as universal access.
        return queryset.alias(
            eligible_codes=Cast('eligible_nationalities', output_field=TextField()),
            excluded_codes=Cast('excluded_nationalities', output_field=TextField()),
        ).filter(
            eligibility_scope__in=(
                'ETHIOPIA_ONLY',
                'ETHIOPIA_AND_OTHERS',
                'OTHER_NATIONALITIES',
            ),
        ).filter(
            eligible_codes__contains=f'"{nationality}"',
        ).exclude(
            excluded_codes__contains=f'"{nationality}"',
        )

    @extend_schema(
        tags=['Opportunities'],
        summary='List published opportunities',
        description=(
            'Lists only published opportunities. Search by title, organization, '
            'description, or country; filter by category, country, level, status, '
            'employment type, work mode, funding, nationality, and featured status. '
            'Education is an alias for level. Closed, expired, and unverified records '
            'are excluded.'
        ),
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
        tags=['Opportunities'],
        summary='Get an opportunity',
        description='Retrieve a published opportunity by its slug.',
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @action(detail=False, methods=['get'], url_path='for-you')
    def for_you(self, request):
        try:
            profile = StudentProfile.objects.prefetch_related('skills').get(user=request.user)
        except StudentProfile.DoesNotExist as error:
            raise ValidationError({
                'profile': 'Complete your student profile to see matched opportunities.'
            }) from error

        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is None:
            page = queryset

        results = [
            {
                'opportunity': OpportunitySerializer(
                    opportunity,
                    context=self.get_serializer_context(),
                ).data,
                'match': match_opportunity(profile, opportunity),
            }
            for opportunity in page
        ]
        if self.paginator is None:
            return Response(results, status=status.HTTP_200_OK)
        return self.get_paginated_response(results)

    @action(detail=True, methods=('post',))
    def archive(self, request, slug=None):
        opportunity = self.get_object()
        opportunity.is_published = False
        opportunity.status = 'ARCHIVED'
        opportunity.save(
            update_fields=('is_published', 'status', 'updated_at'),
        )
        record_security_event(
            'ADMIN_OPPORTUNITY_ARCHIVED',
            actor=request.user,
            details={
                'object_type': 'opportunity',
                'object_id': str(opportunity.pk),
                'title': opportunity.title,
            },
        )
        return Response(self.get_serializer(opportunity).data)


class AdminOpportunitySourceViewSet(viewsets.ModelViewSet):
    serializer_class = OpportunitySourceSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    queryset = OpportunitySource.objects.all()
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = ('source_type', 'collection_method', 'is_active', 'reliability_status')
    search_fields = ('name', 'organization', 'base_url')
    ordering_fields = ('name', 'created_at', 'last_success_at', 'reliability_status')
    ordering = ('name',)
    http_method_names = ('get', 'post', 'patch', 'put', 'head', 'options')

    def perform_create(self, serializer):
        source = serializer.save()
        record_security_event(
            'ADMIN_SOURCE_CREATED',
            actor=self.request.user,
            details={
                'object_type': 'opportunity_source',
                'object_id': str(source.pk),
                'name': source.name,
            },
        )

    def perform_update(self, serializer):
        source = serializer.save()
        record_security_event(
            'ADMIN_SOURCE_UPDATED',
            actor=self.request.user,
            details={
                'object_type': 'opportunity_source',
                'object_id': str(source.pk),
                'name': source.name,
                'changed_fields': sorted(serializer.validated_data.keys()),
            },
        )

    @action(detail=True, methods=('post',))
    def collect(self, request, pk=None):
        source = self.get_object()
        if not source.is_active:
            raise ValidationError({'is_active': 'Enable the source before collecting.'})

        if (source.collection_config or {}).get('target') == 'opportunity':
            from .services.opportunity_collector import collect_opportunity_source

            run = collect_opportunity_source(source)
        else:
            from .services.scholarship_collector import collect_scholarship_source

            run = collect_scholarship_source(source)

        record_security_event(
            'ADMIN_SOURCE_COLLECTION_STARTED',
            actor=request.user,
            details={
                'object_type': 'collection_run',
                'object_id': str(run.pk),
                'source_id': str(source.pk),
                'source_name': source.name,
                'status': run.status,
            },
        )
        return Response(CollectionRunSerializer(run).data, status=status.HTTP_200_OK)


class AdminCollectionRunViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CollectionRunSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    queryset = CollectionRun.objects.select_related('source')
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = ('source', 'status', 'trigger_type')
    search_fields = ('source__name', 'source__organization', 'collector_version')
    ordering_fields = ('started_at', 'finished_at', 'status', 'records_seen')
    ordering = ('-started_at',)


class AdminOpportunitySourceRecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OpportunitySourceRecordSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    queryset = OpportunitySourceRecord.objects.select_related(
        'source',
        'collection_run',
        'opportunity',
        'scholarship',
        'verified_by',
    )
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = (
        'source',
        'source_status',
        'verification_status',
        'opportunity',
    )
    search_fields = ('source_title', 'normalized_title', 'official_source_url')
    ordering_fields = ('last_seen_at', 'verified_at', 'verification_status')
    ordering = ('-last_seen_at',)

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        record_kind = self.request.query_params.get('record_kind')
        if record_kind:
            if record_kind not in ('SCHOLARSHIP', 'PROGRAM_REFERENCE', 'OPPORTUNITY'):
                raise ValidationError({'record_kind': 'Choose a valid source record type.'})
            queryset = queryset.filter(source_payload__record_kind=record_kind)
        return queryset

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def verify(self, request, pk=None):
        record = self.get_object()
        before = record.verification_status
        record.verification_status = 'VERIFIED'
        record.verified_by = request.user
        record.verified_at = timezone.now()
        self._save_record(record)
        record_security_event(
            'ADMIN_SOURCE_RECORD_VERIFIED',
            actor=request.user,
            details={
                'object_type': 'opportunity_source_record',
                'object_id': str(record.pk),
                'source_id': str(record.source_id),
                'before': before,
                'after': record.verification_status,
            },
        )
        return Response(self.get_serializer(record).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def reject(self, request, pk=None):
        return self._set_review_status(request, pk, 'REJECTED')

    @action(detail=True, methods=('post',), url_path='needs-review')
    @transaction.atomic
    def needs_review(self, request, pk=None):
        return self._set_review_status(request, pk, 'NEEDS_REVIEW')

    def _set_review_status(self, request, pk, verification_status):
        record = self.get_object()
        before = record.verification_status
        record.verification_status = verification_status
        record.verified_by = None
        record.verified_at = None
        self._save_record(record)
        record_security_event(
            f'ADMIN_SOURCE_RECORD_{verification_status}',
            actor=request.user,
            details={
                'object_type': 'opportunity_source_record',
                'object_id': str(record.pk),
                'source_id': str(record.source_id),
                'before': before,
                'after': verification_status,
            },
        )
        return Response(self.get_serializer(record).data)

    @staticmethod
    def _save_record(record):
        try:
            record.save()
        except DjangoValidationError as error:
            detail = error.message_dict if hasattr(error, 'message_dict') else error.messages
            raise ValidationError(detail) from error


class AdminTelegramSubmissionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = TelegramSubmissionSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminUser]
    queryset = TelegramAnnouncementDraft.objects.select_related(
        'duplicate_opportunity',
        'duplicate_scholarship',
        'opportunity',
        'scholarship',
        'reviewed_by',
        'approved_by',
    ).prefetch_related('events__actor')
    filter_backends = (
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    )
    filterset_fields = ('status', 'verification_status', 'processing_status')
    search_fields = ('message_text', 'channel_username')
    ordering_fields = ('created_at', 'message_date', 'processed_at', 'status')
    ordering = ('-created_at',)
    http_method_names = ('get', 'patch', 'head', 'options', 'post')

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        submission = self.get_object()
        previous_data = submission.extracted_data
        previous_source_url = submission.official_source_url
        previous_application_url = submission.official_application_url
        serializer = self.get_serializer(
            submission,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        changed_details = sorted(serializer.validated_data.keys())
        if (
            previous_data != updated.extracted_data
            or previous_source_url != updated.official_source_url
            or previous_application_url != updated.official_application_url
        ):
            updated.missing_information = missing_information(updated.extracted_data)
            updated.verification_status = 'NEEDS_REVIEW'
            updated.verification_evidence = []
            updated.official_source_url = ''
            updated.official_application_url = ''
            updated.processing_status = 'PENDING'
            updated.processing_started_at = None
            updated.processed_at = None
            updated.last_processing_error = ''
            updated.duplicate_opportunity = None
            updated.duplicate_scholarship = None
            updated.reviewed_by = None
            updated.reviewed_at = None
            updated.status = 'PENDING'
            updated.save(update_fields=(
                'missing_information',
                'verification_status',
                'verification_evidence',
                'official_source_url',
                'official_application_url',
                'processing_status',
                'processing_started_at',
                'processed_at',
                'last_processing_error',
                'duplicate_opportunity',
                'duplicate_scholarship',
                'reviewed_by',
                'reviewed_at',
                'status',
                'updated_at',
            ))
            TelegramSubmissionEvent.objects.create(
                submission=updated,
                action='EDITED',
                actor=request.user,
                details={'changed_fields': changed_details},
            )
        record_security_event(
            'ADMIN_TELEGRAM_SUBMISSION_UPDATED',
            actor=request.user,
            details={
                'object_type': 'telegram_submission',
                'object_id': str(updated.pk),
                'changed_fields': changed_details,
            },
        )
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=('post',), url_path='retry-search')
    def retry_search(self, request, pk=None):
        submission = self.get_object()
        if submission.status in ('PUBLISHED', 'REJECTED', 'DISMISSED'):
            raise ValidationError({'status': 'Finalized submissions cannot be retried.'})
        submission.processing_status = 'PENDING'
        submission.processing_started_at = None
        submission.save(update_fields=(
            'processing_status',
            'processing_started_at',
            'updated_at',
        ))
        processed = process_submission(submission.pk, force=True)
        record_security_event(
            'ADMIN_TELEGRAM_SUBMISSION_SEARCH_RETRIED',
            actor=request.user,
            details={
                'object_type': 'telegram_submission',
                'object_id': str(processed.pk),
                'processing_status': processed.processing_status,
                'verification_status': processed.verification_status,
            },
        )
        return Response(self.get_serializer(processed).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def verify(self, request, pk=None):
        submission = TelegramAnnouncementDraft.objects.select_for_update().get(
            pk=self.get_object().pk
        )
        if submission.status in ('APPROVED', 'PUBLISHED', 'REJECTED', 'DISMISSED'):
            raise ValidationError({'status': 'This submission is already finalized.'})
        if submission.verification_status == 'DUPLICATE':
            raise ValidationError({
                'verification_status': 'Resolve the duplicate warning before verification.'
            })
        if submission.processing_status != 'SUCCEEDED':
            raise ValidationError({
                'processing_status': 'Retry the official-source search before verification.'
            })

        extracted = submission.extracted_data
        for field in ('title', 'organization', 'category'):
            if not extracted.get(field):
                raise ValidationError({
                    'extracted_data': f'{field.replace("_", " ").title()} is required.'
                })
        source_url = request.data.get(
            'official_source_url',
            submission.official_source_url,
        )
        if not isinstance(source_url, str) or not source_url or len(source_url) > 200:
            raise ValidationError({
                'official_source_url': 'Select an official source URL before verification.'
            })
        try:
            URLValidator(schemes=['https'])(source_url)
        except DjangoValidationError as error:
            raise ValidationError({
                'official_source_url': 'Use a valid HTTPS official source URL.'
            }) from error
        source = find_active_official_source(source_url)
        if not source:
            raise ValidationError({
                'official_source_url': (
                    'Register and activate this official domain in Sources & collection '
                    'before verifying the submission.'
                )
            })

        application_url = request.data.get(
            'official_application_url',
            submission.official_application_url or extracted.get('application_url') or '',
        )
        if application_url is None:
            application_url = ''
        if not isinstance(application_url, str) or len(application_url) > 200:
            raise ValidationError({
                'official_application_url': 'Application URL must be valid text.'
            })
        if application_url:
            try:
                URLValidator(schemes=['http', 'https'])(application_url)
            except DjangoValidationError as error:
                raise ValidationError({
                    'official_application_url': 'Use a valid application URL.'
                }) from error
        deadline = extracted.get('application_deadline')
        if deadline:
            try:
                parsed_deadline = date.fromisoformat(deadline)
            except (TypeError, ValueError) as error:
                raise ValidationError({
                    'extracted_data': 'Application deadline must use YYYY-MM-DD.'
                }) from error
            if parsed_deadline < timezone.localdate():
                raise ValidationError({
                    'verification_status': 'Expired opportunities cannot be verified.'
                })

        submission.official_source_url = source_url
        submission.official_application_url = application_url
        submission.verification_evidence = [
            *submission.verification_evidence,
            {
                'type': 'ADMIN_CONFIRMED',
                'url': source_url,
                'registered_source_id': str(source.pk),
                'verified_by': request.user.get_full_name() or request.user.email,
                'verified_at': timezone.now().isoformat(),
            },
        ]
        submission.verification_status = 'VERIFIED'
        submission.reviewed_by = request.user
        submission.reviewed_at = timezone.now()
        submission.status = 'REVIEWED'
        submission.save(update_fields=(
            'official_source_url',
            'official_application_url',
            'verification_evidence',
            'verification_status',
            'reviewed_by',
            'reviewed_at',
            'status',
            'updated_at',
        ))
        TelegramSubmissionEvent.objects.create(
            submission=submission,
            action='VERIFIED',
            actor=request.user,
            details={
                'source_id': str(source.pk),
                'official_source_url': source_url,
                'official_application_url': application_url,
            },
        )
        record_security_event(
            'ADMIN_TELEGRAM_SUBMISSION_VERIFIED',
            actor=request.user,
            details={
                'object_type': 'telegram_submission',
                'object_id': str(submission.pk),
                'source_id': str(source.pk),
            },
        )
        return Response(self.get_serializer(submission).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def reject(self, request, pk=None):
        submission = TelegramAnnouncementDraft.objects.select_for_update().get(
            pk=self.get_object().pk
        )
        if submission.opportunity_id or submission.scholarship_id:
            self._unpublish_listing(submission)
        submission.status = 'REJECTED'
        submission.save(update_fields=('status', 'updated_at'))
        reason = request.data.get('reason', '')
        if not isinstance(reason, str):
            raise ValidationError({'reason': 'Reason must be text.'})
        TelegramSubmissionEvent.objects.create(
            submission=submission,
            action='REJECTED',
            actor=request.user,
            details={'reason': reason[:1000]},
        )
        record_security_event(
            'ADMIN_TELEGRAM_SUBMISSION_REJECTED',
            actor=request.user,
            details={
                'object_type': 'telegram_submission',
                'object_id': str(submission.pk),
            },
        )
        return Response(self.get_serializer(submission).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def approve(self, request, pk=None):
        submission = TelegramAnnouncementDraft.objects.select_for_update().get(
            pk=self.get_object().pk
        )
        if submission.status == 'APPROVED':
            return Response(self.get_serializer(submission).data)
        if submission.status != 'REVIEWED' or submission.verification_status != 'VERIFIED':
            raise ValidationError({
                'verification_status': 'Verify the official source before approval.'
            })
        category = submission.extracted_data.get('category')
        if (
            (submission.opportunity_id and category == 'SCHOLARSHIP')
            or (submission.scholarship_id and category != 'SCHOLARSHIP')
        ):
            raise ValidationError({
                'extracted_data': 'The category cannot change the type of its linked catalogue record.'
            })

        extracted = submission.extracted_data
        source = find_active_official_source(submission.official_source_url)
        if not source:
            raise ValidationError({
                'official_source_url': 'The verified official source is no longer active.'
            })
        title = extracted.get('title')
        organization = extracted.get('organization')
        application_url = (
            submission.official_application_url
            or extracted.get('application_url')
            or ''
        )
        deadline = extracted.get('application_deadline') or None
        try:
            deadline_date = date.fromisoformat(deadline) if deadline else None
        except ValueError as error:
            raise ValidationError({
                'extracted_data': 'Application deadline must use YYYY-MM-DD.'
            }) from error
        description = extracted.get('description') or submission.message_text
        category = extracted.get('category')
        if category == 'SCHOLARSHIP':
            target = submission.scholarship or Scholarship()
            target.name = title
            target.provider = organization
            target.description = description
            target.short_description = description[:500]
            target.country = extracted.get('country') or ''
            target.application_deadline = deadline_date
            target.application_url = application_url
            target.website_url = submission.official_source_url
            target.status = 'OPEN'
            target.is_published = False
            target.documents_required = extracted.get('required_documents') or []
            target.eligibility = (
                [extracted['eligibility']]
                if extracted.get('eligibility') else []
            )
            target.benefits = (
                [extracted['benefits']]
                if extracted.get('benefits') else []
            )
            target.save()
            target.full_clean()
            scholarship = target
            opportunity = None
            source_record_kind = 'SCHOLARSHIP'
            normalized_organization = organization
        else:
            opportunity_category = {
                'RESEARCH_GRANT': 'GRANT',
                'EXCHANGE_PROGRAM': 'EXCHANGE',
            }.get(category, category)
            if opportunity_category not in dict(Opportunity.CATEGORY_CHOICES):
                raise ValidationError({
                    'extracted_data': 'Select a supported opportunity category.'
                })
            audience = (extracted.get('audience') or '').casefold()
            level = next(
                (
                    key for key, words in (
                        ('HIGH_SCHOOL', ('high school', 'secondary')),
                        ('UNDERGRADUATE', ('undergraduate', 'bachelor')),
                        ('GRADUATE', ('graduate', 'master')),
                        ('POSTGRADUATE', ('postgraduate',)),
                        ('DOCTORATE', ('doctoral', 'phd', 'doctorate')),
                    )
                    if any(word in audience for word in words)
                ),
                'UNKNOWN',
            )
            target = submission.opportunity or Opportunity()
            target.title = title
            target.organization = organization
            target.description = description
            target.short_description = description[:500]
            target.category = opportunity_category
            target.level = level
            target.country = extracted.get('country') or ''
            target.eligibility = (
                [extracted['eligibility']]
                if extracted.get('eligibility') else []
            )
            target.benefits = (
                [extracted['benefits']]
                if extracted.get('benefits') else []
            )
            target.documents_required = extracted.get('required_documents') or []
            target.application_deadline = deadline_date
            target.application_url = application_url
            target.official_website = submission.official_source_url
            target.status = 'OPEN'
            target.is_published = False
            target.save()
            opportunity = target
            scholarship = None
            source_record_kind = 'OPPORTUNITY'
            normalized_organization = organization

        run = CollectionRun.objects.create(
            source=source,
            trigger_type='MANUAL',
            status='SUCCEEDED',
            started_at=timezone.now(),
            finished_at=timezone.now(),
            records_seen=1,
            records_created=1,
            collector_version='telegram-admin-review-1',
            request_metadata={
                'origin': 'telegram',
                'submission_id': str(submission.pk),
            },
        )
        record_values = {
            'collection_run': run,
            'scholarship': scholarship,
            'opportunity': opportunity,
            'official_source_url': submission.official_source_url,
            'official_application_url': application_url,
            'source_title': title,
            'normalized_title': title.casefold(),
            'normalized_organization': normalized_organization.casefold(),
            'normalized_deadline': deadline_date,
            'eligibility_scope': (
                opportunity.eligibility_scope if opportunity else 'UNSPECIFIED'
            ),
            'eligible_nationalities': (
                opportunity.eligible_nationalities if opportunity else []
            ),
            'excluded_nationalities': (
                opportunity.excluded_nationalities if opportunity else []
            ),
            'eligibility_notes': extracted.get('eligibility') or '',
            'source_payload': {
                'record_kind': source_record_kind,
                'telegram_submission_id': str(submission.pk),
                'announcement_url': submission.announcement_url,
                'verification_evidence': submission.verification_evidence,
            },
            'content_hash': fingerprint(submission.message_text),
            'identity_fingerprint': fingerprint(
                f'{title.casefold()}|{normalized_organization.casefold()}|'
                f'{deadline or ""}|{application_url}'
            ),
            'source_status': 'AVAILABLE',
            'verification_status': 'VERIFIED',
            'last_seen_at': timezone.now(),
            'verified_at': timezone.now(),
            'verified_by': request.user,
        }
        source_record_key = (
            f'telegram:{submission.telegram_chat_id}:'
            f'{submission.telegram_message_id}:{submission.telegram_update_id}'
        )
        telegram_key_prefix = (
            f'telegram:{submission.telegram_chat_id}:'
            f'{submission.telegram_message_id}:'
        )
        matching_records = OpportunitySourceRecord.objects.filter(
            source_record_key__startswith=telegram_key_prefix,
        )
        if opportunity:
            matching_records = matching_records.filter(opportunity=opportunity)
        else:
            matching_records = matching_records.filter(scholarship=scholarship)
        record = matching_records.first()
        if record:
            record.source = source
            record.source_record_key = source_record_key
            for field, value in record_values.items():
                setattr(record, field, value)
            record.save()
        else:
            record = OpportunitySourceRecord.objects.create(
                source=source,
                source_record_key=source_record_key,
                **record_values,
            )

        submission.opportunity = opportunity
        submission.scholarship = scholarship
        submission.status = 'APPROVED'
        submission.approved_by = request.user
        submission.approved_at = timezone.now()
        submission.save(update_fields=(
            'opportunity',
            'scholarship',
            'status',
            'approved_by',
            'approved_at',
            'updated_at',
        ))
        TelegramSubmissionEvent.objects.create(
            submission=submission,
            action='APPROVED',
            actor=request.user,
            details={
                'opportunity_id': str(opportunity.pk) if opportunity else None,
                'scholarship_id': str(scholarship.pk) if scholarship else None,
                'source_record_id': str(record.pk),
            },
        )
        record_security_event(
            'ADMIN_TELEGRAM_SUBMISSION_APPROVED',
            actor=request.user,
            details={
                'object_type': 'telegram_submission',
                'object_id': str(submission.pk),
                'opportunity_id': str(opportunity.pk) if opportunity else None,
                'scholarship_id': str(scholarship.pk) if scholarship else None,
            },
        )
        return Response(self.get_serializer(submission).data)

    @action(detail=True, methods=('post',))
    @transaction.atomic
    def publish(self, request, pk=None):
        submission = TelegramAnnouncementDraft.objects.select_for_update().get(
            pk=self.get_object().pk
        )
        if submission.status == 'PUBLISHED':
            return Response(self.get_serializer(submission).data)
        if submission.status != 'APPROVED':
            raise ValidationError({'status': 'Approve this submission before publishing.'})
        try:
            if submission.opportunity_id:
                listing = submission.opportunity
                listing.is_published = True
                listing.save()
                target_id = str(listing.pk)
                target_type = 'opportunity'
            elif submission.scholarship_id:
                listing = submission.scholarship
                listing.is_published = True
                listing.save()
                target_id = str(listing.pk)
                target_type = 'scholarship'
            else:
                raise ValidationError({
                    'status': 'The approved submission has no catalogue record.'
                })
        except DjangoValidationError as error:
            detail = error.message_dict if hasattr(error, 'message_dict') else error.messages
            raise ValidationError(detail) from error

        submission.status = 'PUBLISHED'
        submission.save(update_fields=('status', 'updated_at'))
        TelegramSubmissionEvent.objects.create(
            submission=submission,
            action='PUBLISHED',
            actor=request.user,
            details={'target_type': target_type, 'target_id': target_id},
        )
        record_security_event(
            'ADMIN_TELEGRAM_SUBMISSION_PUBLISHED',
            actor=request.user,
            details={
                'object_type': 'telegram_submission',
                'object_id': str(submission.pk),
                'target_type': target_type,
                'target_id': target_id,
            },
        )
        return Response(self.get_serializer(submission).data)

    @staticmethod
    def _unpublish_listing(submission):
        source_record_key_prefix = (
            f'telegram:{submission.telegram_chat_id}:'
            f'{submission.telegram_message_id}:'
        )
        if submission.opportunity_id:
            listing = submission.opportunity
            if listing.is_published:
                listing.is_published = False
                listing.save(update_fields=('is_published', 'updated_at'))
            OpportunitySourceRecord.objects.filter(
                opportunity_id=listing.pk,
                source_record_key__startswith=source_record_key_prefix,
                verification_status='VERIFIED',
            ).update(
                verification_status='REJECTED',
                verified_at=None,
                verified_by=None,
            )
        if submission.scholarship_id:
            listing = submission.scholarship
            if listing.is_published:
                listing.is_published = False
                listing.save(update_fields=('is_published', 'updated_at'))
            OpportunitySourceRecord.objects.filter(
                scholarship_id=listing.pk,
                source_record_key__startswith=source_record_key_prefix,
                verification_status='VERIFIED',
            ).update(
                verification_status='REJECTED',
                verified_at=None,
                verified_by=None,
            )
