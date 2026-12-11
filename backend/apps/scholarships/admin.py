
"""
Admin configuration for Scholarship model.
"""

import hashlib
import json
from urllib.parse import urlsplit, urlunsplit

from django.contrib import admin
from django.contrib import messages
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.opportunities.models import (
    CollectionRun,
    OpportunitySource,
    OpportunitySourceRecord,
)

from .models import Scholarship


class ScholarshipAdminForm(forms.ModelForm):
    official_source_url = forms.URLField(
        required=False,
        label='Official source page',
        help_text=(
            'On a new manual entry, provide the official provider page used '
            'to verify this scholarship. The listing stays unpublished until '
            'an administrator verifies its source record.'
        ),
    )

    class Meta:
        model = Scholarship
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance._state.adding:
            self.fields['official_source_url'].required = True
        else:
            self.fields['official_source_url'].initial = (
                self.instance.source_records.values_list(
                    'official_source_url',
                    flat=True,
                ).first()
            )

    def clean(self):
        cleaned_data = super().clean()
        if (
            not cleaned_data.get('application_url')
            and cleaned_data.get('website_url')
            and cleaned_data.get('official_source_url')
            and cleaned_data['website_url'].rstrip('/')
            != cleaned_data['official_source_url'].rstrip('/')
        ):
            self.add_error(
                'official_source_url',
                'Without an application URL, the official source page must '
                'match the scholarship website URL.',
            )
        return cleaned_data


@admin.register(Scholarship)
class ScholarshipAdmin(admin.ModelAdmin):
    """Admin for Scholarship."""

    form = ScholarshipAdminForm

    list_display = (
        'name',
        'provider',
        'country',
        'type',
        'level',
        'program_type',
        'provider_type',
        'funding_type',
        'amount',
        'status',
        'is_published',
        'is_featured',
        'application_deadline',
    )

    list_filter = (
        'is_published',
        'status',
        'type',
        'level',
        'program_type',
        'provider_type',
        'funding_type',
        'country',
        'is_featured',
        'is_popular',
    )

    search_fields = ('name', 'provider', 'country', 'description')

    readonly_fields = (
        'view_count',
        'application_count',
        'created_at',
        'updated_at',
    )

    prepopulated_fields = {'slug': ('name',)}

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slug', 'description', 'short_description')
        }),
        ('Organization', {
            'fields': ('provider', 'provider_logo', 'country')
        }),
        ('Details', {
            'fields': (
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
            )
        }),
        ('Eligibility', {
            'fields': (
                'eligibility',
                'nationality_eligibility',
                'target_countries',
                'excluded_countries',
                'residence_eligibility',
                'eligible_residence_countries',
                'excluded_residence_countries',
                'required_gpa',
                'required_skills',
                'minimum_work_experience_years',
                'minimum_age',
                'maximum_age',
                'required_english_tests',
                'english_score_requirements',
                'fields',
            )
        }),
        ('Application', {
            'fields': (
                'application_open_date',
                'application_deadline',
                'study_start_date',
                'duration',
                'application_url',
                'documents_required',
            )
        }),
        ('Manual source verification', {
            'fields': ('official_source_url',)
        }),
        ('Status', {
            'fields': ('status', 'is_published', 'is_featured', 'is_popular')
        }),
        ('Additional', {
            'fields': ('benefits', 'website_url', 'contact_email')
        }),
        ('Statistics', {
            'fields': ('view_count', 'application_count', 'success_rate')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'published_at')
        }),
    )

    actions = [
        'mark_as_featured',
        'mark_as_open',
        'mark_as_closed',
        'mark_as_expired',
        'publish_selected',
        'unpublish_selected',
    ]

    def has_add_permission(self, request):
        return request.user.is_admin and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_admin and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_admin and super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        is_new = obj._state.adding
        source_url = form.cleaned_data.get('official_source_url', '').strip()
        if is_new and not obj.application_url and not obj.website_url:
            obj.website_url = source_url
        if is_new and obj.is_published:
            obj.is_published = False
            self.message_user(
                request,
                'The scholarship was saved unpublished. Verify its source '
                'record before publishing.',
                level=messages.WARNING,
            )

        super().save_model(request, obj, form, change)

        if is_new:
            self._create_manual_source_record(request, obj, source_url)

    def _create_manual_source_record(self, request, scholarship, source_url):
        parts = urlsplit(source_url)
        source_base_url = urlunsplit(
            (parts.scheme, parts.netloc, '/', '', ''),
        )
        source, _ = OpportunitySource.objects.get_or_create(
            base_url=source_base_url,
            defaults={
                'name': scholarship.provider[:200],
                'organization': scholarship.provider[:200],
                'source_type': 'OFFICIAL_PROVIDER',
                'collection_method': 'PERMITTED_HTML',
                'is_active': True,
            },
        )
        if not source.is_active:
            self.message_user(
                request,
                'The official source is inactive. Activate it in Opportunity '
                'Sources before verifying this scholarship.',
                level=messages.ERROR,
            )
            return

        now = timezone.now()
        run = CollectionRun.objects.create(
            source=source,
            status='SUCCEEDED',
            started_at=now,
            finished_at=now,
            records_seen=1,
            records_created=1,
            collector_version='manual-admin-entry',
        )
        source_record_key = f'manual-scholarship-{scholarship.pk}'
        fingerprint = hashlib.sha256(
            f'{source.pk}:{source_record_key}'.encode('utf-8'),
        ).hexdigest()
        payload = {
            'record_kind': 'SCHOLARSHIP',
            'intake_method': 'MANUAL_ADMIN',
            'scholarship_id': str(scholarship.pk),
            'official_source_url': source_url,
            'official_application_url': scholarship.application_url,
            'application_deadline': (
                scholarship.application_deadline.isoformat()
                if scholarship.application_deadline
                else None
            ),
        }
        content_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode('utf-8'),
        ).hexdigest()
        OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            scholarship=scholarship,
            source_record_key=source_record_key,
            official_source_url=source_url,
            official_application_url=scholarship.application_url,
            source_title=scholarship.name,
            normalized_title=scholarship.name.casefold(),
            normalized_organization=scholarship.provider.casefold(),
            normalized_deadline=scholarship.application_deadline,
            source_payload=payload,
            content_hash=content_hash,
            identity_fingerprint=fingerprint,
            verification_status='NEEDS_REVIEW',
        )
        self.message_user(
            request,
            'Manual scholarship saved as a draft with source evidence. Review '
            'and verify its source record before publishing.',
            level=messages.SUCCESS,
        )

    @admin.action(description="Mark selected scholarships as featured")
    def mark_as_featured(self, request, queryset):
        queryset.update(is_featured=True)

    @admin.action(description="Mark selected scholarships as open")
    def mark_as_open(self, request, queryset):
        queryset.update(status='OPEN')

    @admin.action(description="Mark selected scholarships as closed")
    def mark_as_closed(self, request, queryset):
        queryset.update(status='CLOSED', is_published=False)

    @admin.action(description="Mark expired scholarships as expired")
    def mark_as_expired(self, request, queryset):
        updated = queryset.filter(
            application_deadline__lt=timezone.localdate(),
        ).update(status='EXPIRED', is_published=False)
        self.message_user(
            request,
            f'{updated} expired scholarship record(s) marked expired and unpublished.',
            level=messages.SUCCESS,
        )

    @admin.action(description="Publish selected scholarships")
    def publish_selected(self, request, queryset):
        published = 0
        errors = []
        for scholarship in queryset:
            scholarship.is_published = True

            if not scholarship.published_at:
                scholarship.published_at = timezone.now()

            try:
                scholarship.save(
                    update_fields=['is_published', 'published_at', 'updated_at']
                )
            except ValidationError as error:
                errors.append(f'{scholarship.name}: {error}')
            else:
                published += 1

        if published:
            self.message_user(
                request,
                f'{published} scholarship record(s) published.',
                level=messages.SUCCESS,
            )

        if errors:
            self.message_user(
                request,
                'Some scholarships could not be published: '
                + '; '.join(errors),
                level=messages.ERROR,
            )

    @admin.action(description="Unpublish selected scholarships")
    def unpublish_selected(self, request, queryset):
        queryset.update(is_published=False)
