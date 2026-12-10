import hashlib
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.opportunities.models import (
    CollectionRun,
    Opportunity,
    OpportunitySourceRecord,
)

from .scholarship_collector import (
    CollectionError,
    _fetch_https,
    _parse_json_feed,
    _parse_rss,
    _robots_allowed,
)


COLLECTOR_VERSION = 'opportunity-rss-json-1.0'


def _parse_deadline(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def _item_text(item, config, field_key, default=''):
    field = config.get(field_key)
    value = item.get(field) if field else item.get(default)
    if isinstance(value, list):
        value = next((entry for entry in value if isinstance(entry, str)), '')
    return str(value).strip() if value is not None else ''


def collect_opportunity_source(source, *, trigger_type='MANUAL'):
    run = CollectionRun.objects.create(
        source=source,
        trigger_type=trigger_type,
        collector_version=COLLECTOR_VERSION,
    )
    config = source.collection_config or {}

    try:
        if not source.is_active:
            raise CollectionError('source_inactive')
        if config.get('target') != 'opportunity':
            raise CollectionError('source_not_configured_for_opportunities')
        if source.collection_method not in ('RSS', 'API', 'STRUCTURED_DATA'):
            raise CollectionError('collection_method_not_supported')

        feed_url = config.get('feed_url') or source.base_url
        if not _robots_allowed(source, feed_url):
            raise CollectionError('robots_disallowed')

        content = _fetch_https(feed_url)
        if source.collection_method == 'RSS':
            items = _parse_rss(content)
        else:
            items = _parse_json_feed(content, config)

        category = config.get('category', 'OTHER')
        if category not in dict(Opportunity.CATEGORY_CHOICES):
            raise CollectionError('invalid_source_configuration')

        with transaction.atomic():
            for item in items:
                run.records_seen += 1
                title = _item_text(item, config, 'title_field', 'title')
                source_url = _item_text(
                    item,
                    config,
                    'source_url_field',
                    'link',
                )
                application_url = _item_text(
                    item,
                    config,
                    'application_url_field',
                    'application_url',
                )
                description = _item_text(
                    item,
                    config,
                    'description_field',
                    'description',
                )
                deadline = _parse_deadline(
                    _item_text(item, config, 'deadline_field', 'application_deadline')
                )

                if not title or not source_url:
                    run.records_rejected += 1
                    continue

                source_url = source_url[:500]
                source_key = source_url
                payload = {
                    key: value
                    for key, value in item.items()
                    if isinstance(value, (str, int, float, bool, list, dict))
                }
                payload_text = repr(sorted(payload.items()))
                content_hash = hashlib.sha256(payload_text.encode('utf-8')).hexdigest()
                identity_text = f'{title}|{source.organization}|{source_url}'
                identity_hash = hashlib.sha256(identity_text.encode('utf-8')).hexdigest()

                existing_record = OpportunitySourceRecord.objects.select_for_update().filter(
                    source=source,
                    source_record_key=source_key,
                ).first()

                opportunity = (
                    existing_record.opportunity
                    if existing_record and existing_record.opportunity
                    else Opportunity.objects.filter(
                        title__iexact=title,
                        organization__iexact=source.organization,
                    ).first()
                )

                if opportunity is None:
                    opportunity = Opportunity.objects.create(
                        title=title[:300],
                        short_description=description[:500],
                        description=description[:10000] or 'Details available at the official source.',
                        organization=source.organization[:300],
                        country=config.get('country', ''),
                        category=category,
                        application_deadline=deadline,
                        application_url=application_url,
                        official_website=source_url,
                        status='EXPIRED' if deadline and deadline < timezone.localdate() else 'OPEN',
                    )
                    run.records_created += 1
                elif existing_record and existing_record.content_hash == content_hash:
                    run.records_unchanged += 1
                    existing_record.last_seen_at = timezone.now()
                    existing_record.save(update_fields=['last_seen_at', 'updated_at'])
                    continue
                else:
                    opportunity.description = description[:10000] or opportunity.description
                    opportunity.application_deadline = deadline
                    opportunity.application_url = application_url or opportunity.application_url
                    opportunity.official_website = source_url
                    if deadline and deadline < timezone.localdate():
                        opportunity.status = 'EXPIRED'
                        opportunity.is_published = False
                    opportunity.save()
                    run.records_updated += 1

                record_values = {
                    'source': source,
                    'collection_run': run,
                    'opportunity': opportunity,
                    'source_record_key': source_key[:500],
                    'official_source_url': source_url,
                    'official_application_url': application_url,
                    'source_title': title[:500],
                    'normalized_title': title.lower()[:500],
                    'normalized_organization': source.organization.lower()[:300],
                    'normalized_deadline': deadline,
                    'eligibility_scope': 'UNSPECIFIED',
                    'source_payload': payload,
                    'content_hash': content_hash,
                    'identity_fingerprint': identity_hash,
                    'similarity_fingerprint': '',
                    'verification_status': (
                        'EXPIRED'
                        if deadline and deadline < timezone.localdate()
                        else 'NEEDS_REVIEW'
                    ),
                    'last_seen_at': timezone.now(),
                }
                if existing_record:
                    for field, value in record_values.items():
                        setattr(existing_record, field, value)
                    existing_record.save()
                else:
                    OpportunitySourceRecord.objects.create(**record_values)

            run.status = 'SUCCEEDED'
            run.finished_at = timezone.now()
            run.save()

        source.last_success_at = timezone.now()
        source.last_failure_at = None
        source.last_error_code = ''
        source.last_error_message = ''
        source.reliability_status = 'HEALTHY'
        source.save(
            update_fields=[
                'last_success_at',
                'last_failure_at',
                'last_error_code',
                'last_error_message',
                'reliability_status',
                'updated_at',
            ]
        )
        return run
    except CollectionError as error:
        run.status = 'FAILED'
        run.finished_at = timezone.now()
        run.error_count = 1
        run.error_summary = {'code': error.code}
        run.save()
        source.last_failure_at = timezone.now()
        source.last_error_code = error.code
        source.last_error_message = error.code
        source.reliability_status = 'FAILING'
        source.save(
            update_fields=[
                'last_failure_at',
                'last_error_code',
                'last_error_message',
                'reliability_status',
                'updated_at',
            ]
        )
        return run
