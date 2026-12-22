import hashlib
import json
import uuid
from urllib.parse import urlsplit, urlunsplit

from django.utils import timezone

from apps.opportunities.models import (
    CollectionRun,
    OpportunitySource,
    OpportunitySourceRecord,
)


SCHOLARSHIP_EVIDENCE_FIELDS = (
    'name',
    'description',
    'short_description',
    'provider',
    'country',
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
    'minimum_work_experience_years',
    'minimum_age',
    'maximum_age',
    'required_english_tests',
    'english_score_requirements',
    'fields',
    'required_skills',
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
    'benefits',
    'website_url',
)


def _json_value(value):
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool, list, dict)):
        if isinstance(value, list):
            return [_json_value(item) for item in value]
        if isinstance(value, dict):
            return {key: _json_value(item) for key, item in value.items()}
        return value
    return str(value)


def scholarship_evidence_snapshot(scholarship):
    return {
        field: _json_value(getattr(scholarship, field))
        for field in SCHOLARSHIP_EVIDENCE_FIELDS
    }


def _get_source(scholarship, source_url):
    parts = urlsplit(source_url)
    if not parts.scheme or not parts.netloc:
        return None, 'Enter a valid official source URL.'
    source_base_url = urlunsplit((parts.scheme, parts.netloc, '/', '', ''))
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
        return None, (
            'The official source is inactive. Activate it in Opportunity '
            'Sources before verifying this scholarship.'
        )
    return source, None


def _manual_source_payload(scholarship, source_url):
    return {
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
        'scholarship_facts': scholarship_evidence_snapshot(scholarship),
    }


def _content_hash(payload):
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode('utf-8'),
    ).hexdigest()


def create_manual_scholarship_source_record(scholarship, source_url):
    source, error = _get_source(scholarship, source_url)
    if error:
        return None, error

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
    source_record_key = f'manual-scholarship-{scholarship.pk}-{uuid.uuid4()}'
    fingerprint = hashlib.sha256(
        f'{source.pk}:{source_record_key}'.encode('utf-8'),
    ).hexdigest()
    payload = _manual_source_payload(scholarship, source_url)
    record = OpportunitySourceRecord.objects.create(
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
        content_hash=_content_hash(payload),
        identity_fingerprint=fingerprint,
        verification_status='NEEDS_REVIEW',
        last_changed_at=now,
    )
    return record, None


def replace_manual_scholarship_source_record(scholarship, source_url):
    source, error = _get_source(scholarship, source_url)
    if error:
        return None, None, error
    if (
        not scholarship.application_url
        and scholarship.website_url
        and scholarship.website_url.rstrip('/') != source_url.rstrip('/')
    ):
        return None, None, (
            'When there is no application URL, the evidence URL must match '
            'the scholarship website.'
        )

    record = OpportunitySourceRecord.objects.select_for_update().filter(
        scholarship=scholarship,
        source_payload__intake_method='MANUAL_ADMIN',
    ).order_by('-updated_at').first()
    if record is None:
        record, error = create_manual_scholarship_source_record(
            scholarship,
            source_url,
        )
        return record, None, error

    before = {
        'source_id': str(record.source_id),
        'official_source_url': record.official_source_url,
        'official_application_url': record.official_application_url,
        'source_payload': record.source_payload,
        'content_hash': record.content_hash,
        'verification_status': record.verification_status,
        'verified_at': (
            record.verified_at.isoformat()
            if record.verified_at
            else None
        ),
        'verified_by_id': str(record.verified_by_id) if record.verified_by_id else None,
    }
    now = timezone.now()
    run = CollectionRun.objects.create(
        source=source,
        status='SUCCEEDED',
        started_at=now,
        finished_at=now,
        records_seen=1,
        records_updated=1,
        collector_version='manual-admin-evidence-replacement',
    )
    payload = _manual_source_payload(scholarship, source_url)
    record.source = source
    record.collection_run = run
    record.source_record_key = (
        f'manual-scholarship-{scholarship.pk}-{record.pk}'
    )
    record.official_source_url = source_url
    record.official_application_url = scholarship.application_url
    record.source_title = scholarship.name
    record.normalized_title = scholarship.name.casefold()
    record.normalized_organization = scholarship.provider.casefold()
    record.normalized_deadline = scholarship.application_deadline
    record.source_payload = payload
    record.content_hash = _content_hash(payload)
    record.identity_fingerprint = hashlib.sha256(
        f'{source.pk}:{record.source_record_key}'.encode('utf-8'),
    ).hexdigest()
    record.source_status = 'AVAILABLE'
    record.verification_status = 'NEEDS_REVIEW'
    record.verified_at = None
    record.verified_by = None
    record.last_changed_at = now
    record.last_seen_at = now
    record.save()
    return record, before, None
