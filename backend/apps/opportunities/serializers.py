import re
from datetime import date

from rest_framework import serializers

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone

from .models import (
    CollectionRun,
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
    TelegramAnnouncementDraft,
    TelegramSubmissionEvent,
)


def _model_validation_error_detail(error):
    if hasattr(error, 'message_dict'):
        return error.message_dict
    return error.messages


_SECRET_CONFIG_KEY = re.compile(
    r'(secret|token|password|api[_-]?key|authorization|credential)',
    re.IGNORECASE,
)
_REDACTED_CONFIG_VALUE = '[REDACTED]'


def _redact_config(value):
    if isinstance(value, dict):
        return {
            key: (
                _REDACTED_CONFIG_VALUE
                if _SECRET_CONFIG_KEY.search(str(key))
                else _redact_config(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_config(item) for item in value]
    return value


class OpportunitySerializer(serializers.ModelSerializer):
    eligibility = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    benefits = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    documents_required = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    required_skills = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    eligible_nationalities = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    excluded_nationalities = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    verified_sources = serializers.SerializerMethodField()
    source_records = serializers.SerializerMethodField()

    class Meta:
        model = Opportunity
        fields = (
            'id',
            'title',
            'slug',
            'short_description',
            'description',
            'organization',
            'country',
            'location',
            'category',
            'level',
            'eligibility',
            'eligibility_scope',
            'eligible_nationalities',
            'excluded_nationalities',
            'eligibility_notes',
            'benefits',
            'documents_required',
            'required_skills',
            'employment_type',
            'work_mode',
            'compensation_status',
            'compensation_amount',
            'compensation_currency',
            'compensation_period',
            'duration',
            'experience_requirement',
            'minimum_experience_years',
            'application_deadline',
            'application_url',
            'official_website',
            'verified_sources',
            'source_records',
            'status',
            'is_published',
            'is_featured',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'slug', 'created_at', 'updated_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if not request or not request.user.is_authenticated or not request.user.is_admin:
            self.fields.pop('source_records')

    def get_verified_sources(self, opportunity):
        today = timezone.localdate()
        records = OpportunitySourceRecord.objects.filter(
            opportunity=opportunity,
            verification_status='VERIFIED',
            source_status='AVAILABLE',
            verified_at__isnull=False,
            verified_by__role__in=('ADMIN', 'SUPERADMIN'),
            source__is_active=True,
            normalized_deadline=opportunity.application_deadline,
            eligibility_scope=opportunity.eligibility_scope,
            eligible_nationalities=opportunity.eligible_nationalities,
            excluded_nationalities=opportunity.excluded_nationalities,
        ).filter(
            Q(normalized_deadline__isnull=True)
            | Q(normalized_deadline__gte=today)
        ).filter(
            Q(official_application_url=opportunity.application_url)
            | Q(official_source_url=opportunity.application_url)
            | Q(official_source_url=opportunity.official_website)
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

    def get_source_records(self, opportunity):
        return OpportunitySourceRecordSerializer(
            opportunity.source_records.select_related(
                'source',
                'verified_by',
            ),
            many=True,
        ).data

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                _model_validation_error_detail(error)
            ) from error

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                _model_validation_error_detail(error)
            ) from error


class OpportunitySourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpportunitySource
        fields = (
            'id',
            'name',
            'organization',
            'base_url',
            'source_type',
            'collection_method',
            'terms_url',
            'robots_url',
            'collection_config',
            'is_active',
            'collection_interval_hours',
            'last_success_at',
            'last_failure_at',
            'last_error_code',
            'last_error_message',
            'reliability_status',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'last_success_at',
            'last_failure_at',
            'last_error_code',
            'last_error_message',
            'reliability_status',
            'created_at',
            'updated_at',
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['collection_config'] = _redact_config(instance.collection_config)
        return data

    def validate_collection_config(self, value):
        previous = self.instance.collection_config if self.instance else {}

        def restore_or_reject(current, original):
            if isinstance(current, dict):
                restored = {}
                for key, item in current.items():
                    if _SECRET_CONFIG_KEY.search(str(key)):
                        if item == _REDACTED_CONFIG_VALUE and key in original:
                            restored[key] = original[key]
                        else:
                            raise serializers.ValidationError(
                                'Secret values must be configured outside source metadata.'
                            )
                    else:
                        restored[key] = restore_or_reject(
                            item,
                            original.get(key, {}) if isinstance(original, dict) else {},
                        )
                return restored
            if isinstance(current, list):
                original_items = original if isinstance(original, list) else []
                return [
                    restore_or_reject(
                        item,
                        original_items[index] if index < len(original_items) else {},
                    )
                    for index, item in enumerate(current)
                ]
            return current

        return restore_or_reject(value, previous)

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                _model_validation_error_detail(error)
            ) from error

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                _model_validation_error_detail(error)
            ) from error


class CollectionRunSerializer(serializers.ModelSerializer):
    source_name = serializers.CharField(source='source.name', read_only=True)

    class Meta:
        model = CollectionRun
        fields = (
            'id',
            'source',
            'source_name',
            'trigger_type',
            'status',
            'started_at',
            'finished_at',
            'records_seen',
            'records_created',
            'records_updated',
            'records_unchanged',
            'records_flagged_duplicate',
            'records_rejected',
            'error_count',
            'error_summary',
            'collector_version',
        )
        read_only_fields = fields


class OpportunitySourceRecordSerializer(serializers.ModelSerializer):
    source_name = serializers.CharField(source='source.name', read_only=True)
    verified_by_name = serializers.CharField(
        source='verified_by.get_full_name',
        read_only=True,
        allow_null=True,
    )
    record_kind = serializers.CharField(read_only=True)

    class Meta:
        model = OpportunitySourceRecord
        fields = (
            'id',
            'source',
            'source_name',
            'collection_run',
            'opportunity',
            'scholarship',
            'source_title',
            'record_kind',
            'official_source_url',
            'official_application_url',
            'normalized_deadline',
            'source_status',
            'verification_status',
            'verified_at',
            'verified_by',
            'verified_by_name',
            'last_seen_at',
            'last_changed_at',
        )
        read_only_fields = fields


class TelegramSubmissionEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(
        source='actor.get_full_name',
        read_only=True,
        allow_null=True,
    )
    actor_email = serializers.EmailField(
        source='actor.email',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = TelegramSubmissionEvent
        fields = ('id', 'action', 'actor', 'actor_name', 'actor_email', 'details', 'created_at')
        read_only_fields = fields


class TelegramSubmissionSerializer(serializers.ModelSerializer):
    events = serializers.SerializerMethodField()
    duplicate_opportunity_title = serializers.CharField(
        source='duplicate_opportunity.title',
        read_only=True,
        allow_null=True,
    )
    duplicate_scholarship_title = serializers.CharField(
        source='duplicate_scholarship.name',
        read_only=True,
        allow_null=True,
    )
    opportunity_title = serializers.CharField(
        source='opportunity.title',
        read_only=True,
        allow_null=True,
    )
    scholarship_title = serializers.CharField(
        source='scholarship.name',
        read_only=True,
        allow_null=True,
    )
    extracted_data = serializers.JSONField(required=False)
    official_source_url = serializers.URLField(
        required=False,
        allow_blank=True,
        read_only=True,
    )
    official_application_url = serializers.URLField(
        required=False,
        allow_blank=True,
        read_only=True,
    )

    class Meta:
        model = TelegramAnnouncementDraft
        fields = (
            'id',
            'channel_username',
            'telegram_message_id',
            'message_date',
            'announcement_url',
            'message_text',
            'message_metadata',
            'extracted_data',
            'missing_information',
            'verification_status',
            'verification_evidence',
            'official_source_url',
            'official_application_url',
            'duplicate_opportunity',
            'duplicate_scholarship',
            'duplicate_opportunity_title',
            'duplicate_scholarship_title',
            'opportunity',
            'opportunity_title',
            'scholarship',
            'scholarship_title',
            'processing_status',
            'processing_started_at',
            'processed_at',
            'last_processing_error',
            'reviewed_by',
            'reviewed_at',
            'approved_by',
            'approved_at',
            'status',
            'created_at',
            'updated_at',
            'events',
        )
        read_only_fields = (
            'id',
            'channel_username',
            'telegram_message_id',
            'message_date',
            'announcement_url',
            'message_text',
            'message_metadata',
            'missing_information',
            'verification_status',
            'verification_evidence',
            'duplicate_opportunity',
            'duplicate_scholarship',
            'duplicate_opportunity_title',
            'duplicate_scholarship_title',
            'opportunity',
            'opportunity_title',
            'scholarship',
            'scholarship_title',
            'processing_status',
            'processing_started_at',
            'processed_at',
            'last_processing_error',
            'reviewed_by',
            'reviewed_at',
            'approved_by',
            'approved_at',
            'status',
            'created_at',
            'updated_at',
            'events',
        )

    def get_events(self, submission):
        events = submission.events.select_related('actor').all()[:50]
        return TelegramSubmissionEventSerializer(events, many=True).data

    def validate_extracted_data(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError('Extracted details must be an object.')
        allowed = {
            'title',
            'category',
            'organization',
            'country',
            'audience',
            'benefits',
            'eligibility',
            'application_deadline',
            'application_url',
            'description',
            'required_documents',
        }
        unknown = set(value) - allowed
        if unknown:
            raise serializers.ValidationError(
                f'Unsupported extracted fields: {", ".join(sorted(unknown))}.'
            )
        title = value.get('title')
        if title is not None and (
            not isinstance(title, str) or len(title) > 300
        ):
            raise serializers.ValidationError('Title must be a string of 300 characters or fewer.')
        organization = value.get('organization')
        if organization is not None and (
            not isinstance(organization, str) or len(organization) > 300
        ):
            raise serializers.ValidationError(
                'Organization must be a string of 300 characters or fewer.'
            )
        category = value.get('category')
        valid_categories = {
            'SCHOLARSHIP',
            'JOB',
            'INTERNSHIP',
            'FELLOWSHIP',
            'RESEARCH_GRANT',
            'GRANT',
            'TRAINING',
            'COMPETITION',
            'EXCHANGE_PROGRAM',
            'CONFERENCE',
            'VOLUNTEERING',
            'OTHER',
        }
        if category is not None and category not in valid_categories:
            raise serializers.ValidationError('Choose a supported opportunity category.')
        string_fields = (
            'country',
            'audience',
            'benefits',
            'eligibility',
            'description',
        )
        for field in string_fields:
            field_value = value.get(field)
            if field_value is not None and (
                not isinstance(field_value, str) or len(field_value) > 20000
            ):
                raise serializers.ValidationError(
                    f'{field.replace("_", " ").title()} must be text of 20,000 characters or fewer.'
                )
        deadline = value.get('application_deadline')
        if deadline is not None:
            if not isinstance(deadline, str):
                raise serializers.ValidationError('Application deadline must be an ISO date or unknown.')
            try:
                date.fromisoformat(deadline)
            except ValueError as error:
                raise serializers.ValidationError(
                    'Application deadline must use YYYY-MM-DD or be unknown.'
                ) from error
        application_url = value.get('application_url')
        if application_url is not None:
            if not isinstance(application_url, str):
                raise serializers.ValidationError('Application URL must be text or unknown.')
            if application_url:
                serializers.URLField().run_validation(application_url)
        documents = value.get('required_documents')
        if documents is not None and (
            not isinstance(documents, list)
            or any(not isinstance(item, str) or len(item) > 1000 for item in documents)
        ):
            raise serializers.ValidationError(
                'Required documents must be a list of strings or unknown.'
            )
        return value

    def validate(self, attrs):
        if self.instance and self.instance.status in ('APPROVED', 'PUBLISHED'):
            raise serializers.ValidationError(
                'Unpublish or reject this submission before editing its extracted details.'
            )
        return attrs
