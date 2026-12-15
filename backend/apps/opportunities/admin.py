
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    CollectionRun,
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
    TelegramAnnouncementDraft,
)
from .services.opportunity_collector import collect_opportunity_source
from .services.scholarship_collector import collect_scholarship_source


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'organization',
        'category',
        'country',
        'status',
        'application_deadline',
        'is_published',
        'is_featured',
        'verified_source_count',
    )

    list_filter = (
        'is_published',
        'category',
        'status',
        'country',
        'level',
        'is_featured',
    )

    search_fields = (
        'title',
        'organization',
        'country',
        'description',
    )

    readonly_fields = (
        'id',
        'slug',
        'created_at',
        'updated_at',
    )

    fieldsets = (
        ('Opportunity', {
            'fields': (
                'title',
                'slug',
                'short_description',
                'description',
                'organization',
                'country',
                'location',
                'category',
                'level',
                'required_skills',
            )
        }),
        ('Employment and compensation', {
            'fields': (
                'employment_type',
                'work_mode',
                'compensation_status',
                'compensation_amount',
                'compensation_currency',
                'compensation_period',
                'duration',
                'experience_requirement',
                'minimum_experience_years',
            )
        }),
        ('Eligibility and benefits', {
            'fields': (
                'eligibility',
                'eligibility_scope',
                'eligible_nationalities',
                'excluded_nationalities',
                'eligibility_notes',
                'benefits',
            )
        }),
        ('Required documents', {
            'fields': ('documents_required',)
        }),
        ('Application', {
            'fields': (
                'application_deadline',
                'application_url',
                'official_website',
                'status',
            )
        }),
        ('Publication', {
            'fields': (
                'is_published',
                'is_featured',
            )
        }),
        ('Timestamps', {
            'fields': (
                'id',
                'created_at',
                'updated_at',
            )
        }),
    )

    actions = (
        'publish_selected',
        'unpublish_selected',
        'mark_selected_closed',
        'mark_selected_expired',
    )

    def has_add_permission(self, request):
        return request.user.is_admin and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_admin and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description='Verified sources')
    def verified_source_count(self, opportunity):
        return opportunity.source_records.filter(
            verification_status='VERIFIED',
            source_status='AVAILABLE',
            verified_at__isnull=False,
            verified_by__role__in=('ADMIN', 'SUPERADMIN'),
            source__is_active=True,
        ).count()

    @admin.action(description='Publish selected opportunities')
    def publish_selected(self, request, queryset):
        published = 0
        errors = []

        for opportunity in queryset:
            opportunity.is_published = True

            try:
                opportunity.save()
            except ValidationError as error:
                errors.append(
                    f'{opportunity.title}: {error}'
                )
            else:
                published += 1

        if published:
            self.message_user(
                request,
                f'{published} opportunity record(s) published.',
                level=messages.SUCCESS,
            )

        if errors:
            self.message_user(
                request,
                'Some opportunities could not be published: '
                + '; '.join(errors),
                level=messages.ERROR,
            )

    @admin.action(description='Unpublish selected opportunities')
    def unpublish_selected(self, request, queryset):
        updated = queryset.update(is_published=False)

        self.message_user(
            request,
            f'{updated} opportunity record(s) unpublished.',
            level=messages.SUCCESS,
        )

    @admin.action(description='Close selected opportunities')
    def mark_selected_closed(self, request, queryset):
        updated = queryset.update(
            status='CLOSED',
            is_published=False,
            updated_at=timezone.now(),
        )
        self.message_user(
            request,
            f'{updated} opportunity record(s) closed and unpublished.',
            level=messages.SUCCESS,
        )

    @admin.action(description='Mark selected opportunities expired')
    def mark_selected_expired(self, request, queryset):
        updated = queryset.filter(
            application_deadline__lt=timezone.localdate(),
        ).update(
            status='EXPIRED',
            is_published=False,
            updated_at=timezone.now(),
        )
        self.message_user(
            request,
            f'{updated} expired opportunity record(s) marked expired and unpublished.',
            level=messages.SUCCESS,
        )


@admin.register(OpportunitySource)
class OpportunitySourceAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'organization',
        'source_type',
        'collection_method',
        'is_active',
        'reliability_status',
        'last_success_at',
        'updated_at',
    )

    list_filter = (
        'is_active',
        'source_type',
        'collection_method',
        'reliability_status',
    )

    search_fields = (
        'name',
        'organization',
        'base_url',
    )

    readonly_fields = (
        'last_success_at',
        'last_failure_at',
        'last_error_code',
        'last_error_message',
        'created_at',
        'updated_at',
    )

    actions = (
        'collect_scholarship_feed',
        'collect_opportunity_feed',
    )

    date_hierarchy = 'updated_at'

    @admin.action(description='Collect one selected scholarship feed')
    def collect_scholarship_feed(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(
                request,
                'Select exactly one source for manual collection.',
                level=messages.ERROR,
            )
            return

        source = queryset.get()
        if (source.collection_config or {}).get('target') != 'scholarship':
            self.message_user(
                request,
                'The selected source must be configured for scholarships.',
                level=messages.ERROR,
            )
            return

        run = collect_scholarship_source(source, allow_inactive=True)
        level = (
            messages.ERROR
            if run.status == 'FAILED'
            else messages.WARNING
            if run.status == 'PARTIAL'
            else messages.SUCCESS
        )
        self.message_user(
            request,
            f'Collection {run.status.lower()}: {run.records_seen} seen, '
            f'{run.records_created} staged, {run.records_updated} updated, '
            f'{run.records_flagged_duplicate} possible duplicates, '
            f'{run.records_rejected} rejected. Feed records remain unpublished '
            'until reviewed.',
            level=level,
        )

    @admin.action(description='Collect one selected official opportunity feed')
    def collect_opportunity_feed(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(
                request,
                'Select exactly one source for manual collection.',
                level=messages.ERROR,
            )
            return

        source = queryset.get()
        if (source.collection_config or {}).get('target') != 'opportunity':
            self.message_user(
                request,
                'The selected source must be configured for opportunities.',
                level=messages.ERROR,
            )
            return

        run = collect_opportunity_source(source, allow_inactive=True)
        level = (
            messages.ERROR
            if run.status == 'FAILED'
            else messages.WARNING
            if run.status == 'PARTIAL'
            else messages.SUCCESS
        )
        self.message_user(
            request,
            f'Collection {run.status.lower()}: {run.records_seen} seen, '
            f'{run.records_created} staged, {run.records_updated} updated, '
            f'{run.records_flagged_duplicate} possible duplicates, '
            f'{run.records_rejected} rejected. Feed records remain unpublished '
            'until reviewed.',
            level=level,
        )


@admin.register(CollectionRun)
class CollectionRunAdmin(admin.ModelAdmin):
    list_display = (
        'source',
        'status',
        'trigger_type',
        'started_at',
        'finished_at',
        'records_seen',
        'records_created',
        'records_updated',
        'error_count',
    )

    list_filter = (
        'status',
        'trigger_type',
        'source',
    )

    search_fields = (
        'source__name',
        'source__organization',
        'collector_version',
    )

    readonly_fields = (
        'source',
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
        'request_metadata',
    )

    date_hierarchy = 'started_at'


@admin.register(OpportunitySourceRecord)
class OpportunitySourceRecordAdmin(admin.ModelAdmin):
    review_editable_fields = {
        'scholarship',
        'opportunity',
        'official_application_url',
        'normalized_deadline',
        'source_status',
        'eligibility_scope',
        'eligible_nationalities',
        'excluded_nationalities',
        'eligibility_notes',
    }

    list_display = (
        'source_title',
        'record_kind',
        'source',
        'scholarship',
        'opportunity',
        'source_status',
        'verification_status',
        'last_seen_at',
        'duplicate_count',
    )

    list_filter = (
        'source_status',
        'verification_status',
        'source',
    )

    search_fields = (
        'source_title',
        'normalized_title',
        'source_record_key',
        'official_source_url',
    )

    readonly_fields = (
        'record_kind',
        'verified_at',
        'verified_by',
        'created_at',
        'updated_at',
    )

    date_hierarchy = 'last_seen_at'

    actions = (
        'mark_selected_verified',
        'mark_selected_needs_review',
        'reject_selected',
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return tuple(
                field.name
                for field in self.model._meta.fields
                if field.name not in self.review_editable_fields
            ) + ('record_kind',)
        return self.readonly_fields

    def has_add_permission(self, request):
        return request.user.is_admin and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_admin and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_admin and super().has_delete_permission(request, obj)

    @admin.display(description='Duplicate source records')
    def duplicate_count(self, record):
        if not record.identity_fingerprint:
            return 0
        duplicate_query = Q(identity_fingerprint=record.identity_fingerprint)
        if record.similarity_fingerprint:
            duplicate_query |= Q(
                similarity_fingerprint=record.similarity_fingerprint,
            )
        return OpportunitySourceRecord.objects.filter(
            duplicate_query,
        ).exclude(pk=record.pk).count()

    @admin.display(description='Record kind')
    def record_kind(self, record):
        return record.record_kind

    @admin.action(description='Verify selected records')
    def mark_selected_verified(self, request, queryset):
        verified = 0
        errors = []

        records = queryset.select_related(
            'opportunity',
            'scholarship',
        )

        for record in records:
            record.verification_status = 'VERIFIED'
            record.verified_at = timezone.now()
            record.verified_by = request.user

            try:
                with transaction.atomic():
                    record.save()
            except ValidationError as error:
                errors.append(
                    f'{record.source_title}: {error}'
                )
            else:
                verified += 1

        if verified:
            self.message_user(
                request,
                f'{verified} source record(s) verified.',
                level=messages.SUCCESS,
            )

        if errors:
            self.message_user(
                request,
                'Some source records could not be verified: '
                + '; '.join(errors),
                level=messages.ERROR,
            )

    @admin.action(description='Mark selected records as needing review')
    def mark_selected_needs_review(self, request, queryset):
        self._set_verification_status(
            request,
            queryset,
            'NEEDS_REVIEW',
            'marked as needing review',
        )

    @admin.action(description='Reject selected records')
    def reject_selected(self, request, queryset):
        self._set_verification_status(
            request,
            queryset,
            'REJECTED',
            'rejected',
        )

    def _set_verification_status(
        self,
        request,
        queryset,
        status,
        description,
    ):
        updated = 0
        errors = []

        records = queryset.select_related('opportunity')

        for record in records:
            record.verification_status = status
            record.verified_at = None
            record.verified_by = None

            try:
                with transaction.atomic():
                    if (
                        record.opportunity_id
                        and record.opportunity.is_published
                    ):
                        record.opportunity.is_published = False
                        record.opportunity.save()

                    record.save()

            except ValidationError as error:
                errors.append(
                    f'{record.source_title}: {error}'
                )
            else:
                updated += 1

        if updated:
            self.message_user(
                request,
                f'{updated} source record(s) {description}.',
                level=messages.SUCCESS,
            )

        if errors:
            self.message_user(
                request,
                'Some source records could not be updated: '
                + '; '.join(errors),
                level=messages.ERROR,
            )


@admin.register(TelegramAnnouncementDraft)
class TelegramAnnouncementDraftAdmin(admin.ModelAdmin):
    list_display = (
        'channel_username',
        'telegram_message_id',
        'status',
        'message_date',
        'created_at',
    )
    list_filter = ('status', 'channel_username')
    search_fields = ('message_text', 'announcement_url')
    readonly_fields = (
        'telegram_update_id',
        'telegram_chat_id',
        'telegram_message_id',
        'channel_username',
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
        'opportunity',
        'scholarship',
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
    )
    actions = ()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_admin and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False
