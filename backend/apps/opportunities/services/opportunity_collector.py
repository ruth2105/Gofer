import hashlib
import json
import re
from datetime import date, datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.opportunities.models import (
    Opportunity,
    OpportunitySourceRecord,
)

from .collection_runs import start_collection_run
from .scholarship_collector import (
    CollectionError,
    _fetch_https,
    _load_robots_parser,
    _parse_json_feed,
    _parse_rss,
    _robots_allowed,
)


COLLECTOR_VERSION = 'opportunity-rss-json-2.0'
MAX_DESCRIPTION_CHARS = 400
MAX_RECORDS_PER_RUN = 20


def _text(value):
    if isinstance(value, list):
        value = next((entry for entry in value if isinstance(entry, str)), '')
    if isinstance(value, dict):
        return ''
    return ' '.join(str(value).split()) if value is not None else ''


def _parse_deadline(value):
    candidate = _text(value)
    if not candidate:
        return None

    try:
        return date.fromisoformat(candidate[:10])
    except ValueError:
        pass

    candidate = candidate.split(' - ', 1)[0].strip()
    for date_format in (
        '%d %b %Y',
        '%d %B %Y',
        '%b %d, %Y',
        '%B %d, %Y',
        '%d/%m/%Y',
        '%Y/%m/%d',
    ):
        try:
            return datetime.strptime(candidate, date_format).date()
        except ValueError:
            continue
    return None


def _get_path(item, dotted_path):
    value = item
    for part in dotted_path.split('.'):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _field(item, config, config_name, default):
    path = config.get(f'{config_name}_field')
    return _get_path(item, path) if path else item.get(default)


class _EuraxessListingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self._item = None
        self._pending_country = ''
        self._pending_offer_type = ''
        self._in_primary_meta = False
        self._capture_kind = ''
        self._capture_tag = ''
        self._capture_depth = 0
        self._capture_parts = []

    def _begin_capture(self, kind, tag):
        self._capture_kind = kind
        self._capture_tag = tag
        self._capture_depth = 1
        self._capture_parts = []

    def _finish_capture(self):
        value = _text(' '.join(self._capture_parts))
        if self._capture_kind == 'country':
            self._pending_country = value
        elif self._capture_kind == 'offer_type':
            self._pending_offer_type = value
        elif self._item is not None and self._capture_kind in (
            'title',
            'organization',
            'description',
            'location',
        ):
            key = {
                'title': 'title',
                'organization': 'organization',
                'description': 'description',
                'location': 'location',
            }[self._capture_kind]
            self._item[key] = value
        self._capture_kind = ''
        self._capture_tag = ''
        self._capture_depth = 0
        self._capture_parts = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = attributes.get('class', '').split()
        if self._capture_tag == 'div' and tag == 'div':
            self._capture_depth += 1

        if tag == 'article' and 'ecl-content-item' in classes:
            self._item = {
                'country': self._pending_country,
                'category': (
                    self._pending_offer_type.upper()
                    if self._pending_offer_type.upper()
                    in dict(Opportunity.CATEGORY_CHOICES)
                    else 'JOB'
                ),
            }
            self._pending_country = ''
            self._pending_offer_type = ''
        elif self._item is None and tag == 'span':
            if 'ecl-label--highlight' in classes:
                self._begin_capture('country', 'span')
            elif 'ecl-label--low' in classes:
                self._begin_capture('offer_type', 'span')
        elif self._item is not None:
            if tag == 'h3' and 'ecl-content-block__title' in classes:
                self._begin_capture('title', 'h3')
            elif tag == 'ul' and 'ecl-content-block__primary-meta-container' in classes:
                self._in_primary_meta = True
            elif tag == 'div' and 'ecl-content-block__description' in classes:
                self._begin_capture('description', 'div')
            elif tag == 'div' and any(
                class_name.startswith('id-Work-Locations')
                for class_name in classes
            ):
                self._begin_capture('location', 'div')
            elif (
                tag == 'div'
                and any(
                    class_name.startswith('id-Application-Deadline')
                    for class_name in classes
                )
            ):
                self._capture_kind = 'deadline'
                self._capture_tag = 'div'
                self._capture_depth = 1
                self._capture_parts = []
            elif tag == 'a' and self._capture_kind == 'title':
                href = attributes.get('href', '')
                if re.fullmatch(r'/jobs/\d+', urlsplit(href).path):
                    self._item['url'] = href
            elif tag == 'a' and self._in_primary_meta and not self._item.get(
                'organization'
            ):
                self._begin_capture('organization', 'a')
            elif tag == 'time' and self._capture_kind == 'deadline':
                self._item['deadline'] = attributes.get('datetime', '')

    def handle_data(self, data):
        if self._capture_kind:
            self._capture_parts.append(data)

    def handle_endtag(self, tag):
        if self._capture_tag == 'div' and tag == 'div':
            self._capture_depth -= 1
            if self._capture_depth == 0:
                self._finish_capture()
        elif self._capture_tag == tag:
            self._finish_capture()
        if tag == 'ul' and self._in_primary_meta:
            self._in_primary_meta = False
        elif tag == 'article' and self._item is not None:
            if self._item.get('title') and self._item.get('url'):
                self.items.append(self._item)
            self._item = None


class _EuraxessDetailParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.fields = {}
        self.description_parts = []
        self.application_links = []
        self._capture = ''
        self._buffer = []
        self._field_name = ''
        self._section = ''
        self._application_link = None
        self._application_link_text = []
        self.deadline_datetime = ''

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'h1':
            self._capture = 'title'
            self._buffer = []
        elif tag == 'dt':
            self._capture = 'field_name'
            self._buffer = []
        elif tag == 'dd':
            self._capture = 'field_value'
            self._buffer = []
        elif tag == 'h2':
            self._section = attributes.get('id', '').casefold()
        elif tag == 'time' and self._field_name.casefold() == 'application deadline':
            self.deadline_datetime = attributes.get('datetime', '')
        elif tag == 'a' and self._section == 'where-to-apply':
            self._application_link = attributes.get('href', '')
            self._application_link_text = []

    def handle_data(self, data):
        if self._capture:
            self._buffer.append(data)
        if self._section == 'offer-description':
            self.description_parts.append(data)
        if self._application_link:
            self._application_link_text.append(data)

    def handle_endtag(self, tag):
        if tag == 'h1' and self._capture == 'title':
            self.title_parts.extend(self._buffer)
            self._capture = ''
        elif tag == 'dt' and self._capture == 'field_name':
            self._field_name = _text(' '.join(self._buffer))
            self._capture = ''
        elif tag == 'dd' and self._capture == 'field_value':
            if self._field_name:
                self.fields[self._field_name.casefold()] = _text(
                    ' '.join(self._buffer)
                )
            self._capture = ''
        elif tag == 'a' and self._application_link:
            self.application_links.append((
                self._application_link,
                _text(' '.join(self._application_link_text)),
            ))
            self._application_link = None
            self._application_link_text = []


def _parse_euraxess_job(content, source_url, source, fallback_title=''):
    parser = _EuraxessDetailParser()
    parser.feed(content.decode('utf-8', errors='replace'))
    parser.close()

    title = _text(' '.join(parser.title_parts))
    if not title or title.casefold() in ('job offer', 'job opportunity'):
        title = _text(fallback_title)
    fields = parser.fields
    description = _text(' '.join(parser.description_parts))
    deadline = _parse_deadline(
        parser.deadline_datetime
        or fields.get('application deadline')
    )
    application_url = ''
    for href, link_text in parser.application_links:
        candidate = urljoin(source_url, href)
        if (
            urlsplit(candidate).scheme == 'https'
            and (
                'apply' in link_text.casefold()
                or 'application' in link_text.casefold()
            )
        ):
            application_url = candidate
            break

    contract = fields.get('type of contract', '')
    job_status = fields.get('job status', '')
    searchable_text = f'{title} {contract} {description}'.casefold()
    if 'internship' in searchable_text or 'intern' in contract.casefold():
        category = 'INTERNSHIP'
    elif 'fellowship' in title.casefold():
        category = 'FELLOWSHIP'
    else:
        category = 'JOB'

    if 'part-time' in job_status.casefold():
        employment_type = 'PART_TIME'
    elif 'full-time' in job_status.casefold():
        employment_type = 'FULL_TIME'
    elif 'temporary' in contract.casefold() or 'fixed-term' in contract.casefold():
        employment_type = 'TEMPORARY'
    elif 'contract' in contract.casefold():
        employment_type = 'CONTRACT'
    else:
        employment_type = 'UNKNOWN'

    status_text = fields.get('application status', '').upper()
    if deadline and deadline < timezone.localdate():
        status = 'EXPIRED'
    elif status_text in ('CLOSED', 'EXPIRED'):
        status = status_text
    elif status_text == 'UPCOMING':
        status = 'UPCOMING'
    else:
        status = 'OPEN'

    return {
        'title': title,
        'organization': (
            fields.get('organisation/company')
            or fields.get('organisation')
            or fields.get('employer')
            or source.organization
        ),
        'country': fields.get('country', ''),
        'location': fields.get('work locations', ''),
        'category': category,
        'employment_type': employment_type,
        'description': description[:MAX_DESCRIPTION_CHARS],
        'application_url': application_url,
        'official_url': source_url,
        'deadline': deadline,
        'status': status,
        'level': 'ALL_LEVELS',
        'key': source_url,
        'record_kind': 'OPPORTUNITY',
    }


def _parse_euraxess_jobs(content, source, config, failures, robots_parser):
    parser = _EuraxessListingParser()
    parser.feed(content.decode('utf-8', errors='replace'))
    parser.close()

    max_records = config.get('max_records', 10)
    if type(max_records) is not int or not 1 <= max_records <= MAX_RECORDS_PER_RUN:
        raise CollectionError('invalid_source_configuration')

    records = []
    seen_urls = set()
    for listing in parser.items:
        relative_url = listing['url']
        detail_url = urljoin(source.base_url, relative_url)
        parsed_url = urlsplit(detail_url)
        if (
            parsed_url.scheme != 'https'
            or parsed_url.hostname != 'euraxess.ec.europa.eu'
            or not re.fullmatch(r'/jobs/\d+', parsed_url.path)
            or detail_url in seen_urls
        ):
            continue
        seen_urls.add(detail_url)
        item = {
            **listing,
            'key': detail_url,
            'official_url': detail_url,
            'application_url': '',
            'description': listing.get('description', ''),
            'record_kind': 'OPPORTUNITY',
        }
        if not _robots_allowed(source, detail_url, robots_parser):
            failures.append('robots_disallowed')
            records.append(item)
            if len(records) >= max_records:
                break
            continue
        try:
            detail = _fetch_https(detail_url)
        except CollectionError as error:
            failures.append(error.code)
            records.append(item)
            if len(records) >= max_records:
                break
            continue
        item = _parse_euraxess_job(
            detail,
            detail_url,
            source,
            fallback_title=listing.get('title', ''),
        )
        for key, value in listing.items():
            if not item.get(key):
                item[key] = value
        item['key'] = detail_url
        item['official_url'] = detail_url
        item['record_kind'] = 'OPPORTUNITY'
        if item['title']:
            records.append(item)
        if len(records) >= max_records:
            break
    return records


def _normalize_choice(value, choices, default):
    value = _text(value).upper().replace('-', '_').replace(' ', '_')
    return value if value in {choice[0] for choice in choices} else default


def _list_value(value):
    values = value if isinstance(value, list) else [value]
    return [
        text[:500]
        for item in values[:20]
        if (text := _text(item))
    ]


def _map_item(item, source, config):
    if not isinstance(item, dict):
        raise ValueError('Feed item must be an object.')

    title = _text(item.get('title') or _field(item, config, 'title', 'title'))
    official_url = _text(
        item.get('official_url')
        or _field(
            item,
            config,
            'source_url',
            'link' if source.collection_method == 'RSS' else 'url',
        )
    )
    key = _text(
        item.get('key')
        or _field(
            item,
            config,
            'id',
            'guid' if source.collection_method == 'RSS' else 'id',
        )
        or official_url
    )
    if not title or not official_url or not key:
        raise ValueError('Feed item is missing a title, stable identifier, or source URL.')
    if urlsplit(official_url).scheme.lower() != 'https':
        raise ValueError('Source item URL must use HTTPS.')

    application_url = _text(
        item.get('application_url')
        or _field(item, config, 'application_url', 'application_url')
    )
    if application_url and urlsplit(application_url).scheme.lower() != 'https':
        application_url = ''

    description = _text(
        item.get('description')
        or _field(item, config, 'description', 'description')
    )[:MAX_DESCRIPTION_CHARS]
    deadline_value = item.get('deadline')
    if deadline_value is None:
        deadline_value = _field(
            item,
            config,
            'deadline',
            'application_deadline' if source.collection_method == 'RSS' else 'deadline',
        )
    deadline = deadline_value if isinstance(deadline_value, date) else _parse_deadline(deadline_value)
    if isinstance(deadline, datetime):
        deadline = deadline.date()

    category_value = item.get('category') or config.get('category', 'OTHER')
    category = _normalize_choice(
        category_value,
        Opportunity.CATEGORY_CHOICES,
        'OTHER',
    )
    if category == 'OTHER':
        searchable = f'{title} {description}'.casefold()
        if 'internship' in searchable:
            category = 'INTERNSHIP'
        elif 'fellowship' in searchable:
            category = 'FELLOWSHIP'
        elif 'research grant' in searchable or 'grant opportunity' in searchable:
            category = 'GRANT'

    status = _normalize_choice(
        item.get('status') or item.get('application_status'),
        Opportunity.STATUS_CHOICES,
        'OPEN',
    )
    if deadline and deadline < timezone.localdate():
        status = 'EXPIRED'

    organization = _text(item.get('organization') or config.get('organization'))
    if not organization:
        organization = source.organization
    normalized_title = ' '.join(title.casefold().split())
    normalized_organization = ' '.join(organization.casefold().split())
    identity_fingerprint = hashlib.sha256(
        f'{normalized_title}|{normalized_organization}'.encode('utf-8')
    ).hexdigest()
    similarity_fingerprint = hashlib.sha256(
        normalized_title.encode('utf-8')
    ).hexdigest()

    mapped = {
        'key': f'feed:{hashlib.sha256(key.encode("utf-8")).hexdigest()}',
        'title': title[:300],
        'short_description': description[:500],
        'description': description or 'Details are available on the official source page.',
        'organization': organization[:300],
        'country': _text(item.get('country') or config.get('country'))[:150],
        'location': _text(item.get('location'))[:250],
        'category': category,
        'level': _normalize_choice(
            item.get('level'),
            Opportunity.LEVEL_CHOICES,
            'ALL_LEVELS',
        ),
        'eligibility': _list_value(item.get('eligibility')),
        'benefits': _list_value(item.get('benefits')),
        'documents_required': _list_value(item.get('documents_required')),
        'required_skills': _list_value(item.get('required_skills')),
        'employment_type': _normalize_choice(
            item.get('employment_type'),
            Opportunity.EMPLOYMENT_TYPE_CHOICES,
            'UNKNOWN',
        ),
        'work_mode': _normalize_choice(
            item.get('work_mode'),
            Opportunity.WORK_MODE_CHOICES,
            'UNKNOWN',
        ),
        'compensation_status': _normalize_choice(
            item.get('compensation_status'),
            Opportunity.COMPENSATION_STATUS_CHOICES,
            'UNKNOWN',
        ),
        'application_deadline': deadline,
        'application_url': application_url,
        'official_website': official_url,
        'status': status,
        'normalized_title': normalized_title[:500],
        'normalized_organization': normalized_organization[:300],
        'identity_fingerprint': identity_fingerprint,
        'similarity_fingerprint': similarity_fingerprint,
    }
    mapped['payload'] = {
        'record_kind': 'OPPORTUNITY',
        'title': mapped['title'],
        'source_url': official_url[:2000],
        'application_url': application_url[:2000],
        'description_excerpt': description,
        'deadline': deadline.isoformat() if deadline else '',
        'category': category,
        'organization': mapped['organization'],
        'country': mapped['country'],
        'location': mapped['location'],
        'level': mapped['level'],
        'eligibility': mapped['eligibility'],
        'benefits': mapped['benefits'],
        'documents_required': mapped['documents_required'],
        'required_skills': mapped['required_skills'],
        'employment_type': mapped['employment_type'],
        'work_mode': mapped['work_mode'],
        'compensation_status': mapped['compensation_status'],
        'status': mapped['status'],
    }
    mapped['content_hash'] = hashlib.sha256(
        json.dumps(mapped['payload'], sort_keys=True, ensure_ascii=False).encode('utf-8')
    ).hexdigest()
    return mapped


def _opportunity_defaults(observation):
    return {
        'title': observation['title'],
        'short_description': observation['short_description'],
        'description': observation['description'],
        'organization': observation['organization'],
        'country': observation['country'],
        'location': observation['location'],
        'category': observation['category'],
        'level': observation['level'],
        'eligibility': observation['eligibility'],
        'benefits': observation['benefits'],
        'documents_required': observation['documents_required'],
        'required_skills': observation['required_skills'],
        'employment_type': observation['employment_type'],
        'work_mode': observation['work_mode'],
        'compensation_status': observation['compensation_status'],
        'application_deadline': observation['application_deadline'],
        'application_url': observation['application_url'],
        'official_website': observation['official_website'],
        'status': observation['status'],
    }


def _store_observation(source, run, observation, now):
    record = OpportunitySourceRecord.objects.select_for_update().filter(
        source=source,
        source_record_key=observation['key'],
    ).first()
    matching_records = OpportunitySourceRecord.objects.select_related(
        'opportunity'
    ).filter(
        Q(identity_fingerprint=observation['identity_fingerprint'])
        | Q(similarity_fingerprint=observation['similarity_fingerprint'])
    )
    if record:
        matching_records = matching_records.exclude(pk=record.pk)
    other_records = list(matching_records)
    duplicate = bool(other_records)

    opportunity = record.opportunity if record and record.opportunity_id else None
    if opportunity is None:
        opportunity = next(
            (
                existing.opportunity
                for existing in other_records
                if existing.identity_fingerprint == observation['identity_fingerprint']
                and existing.opportunity_id
            ),
            None,
        )

    if opportunity is None:
        opportunity = Opportunity.objects.filter(
            title__iexact=observation['title'],
            organization__iexact=observation['organization'],
        ).first()

    published_duplicate = bool(
        opportunity
        and opportunity.is_published
        and (record is None or record.opportunity_id is None)
    )
    if published_duplicate:
        duplicate = True

    if record and record.content_hash == observation['content_hash']:
        expired = observation['status'] == 'EXPIRED'
        record.collection_run = run
        record.last_seen_at = now
        if expired and record.verification_status != 'EXPIRED':
            record.verification_status = 'EXPIRED'
            record.verified_at = None
            record.verified_by = None
            record.save(update_fields=[
                'collection_run',
                'last_seen_at',
                'verification_status',
                'verified_at',
                'verified_by',
                'updated_at',
            ])
            if opportunity:
                opportunity.is_published = False
                opportunity.status = 'EXPIRED'
                opportunity.save(update_fields=['is_published', 'status', 'updated_at'])
        else:
            record.save(update_fields=['collection_run', 'last_seen_at', 'updated_at'])
        return 'unchanged', duplicate

    if opportunity is None and not published_duplicate:
        opportunity = Opportunity.objects.create(**_opportunity_defaults(observation))
    elif record or not duplicate:
        for field, value in _opportunity_defaults(observation).items():
            setattr(opportunity, field, value)
        opportunity.is_published = False
        opportunity.save()

    linked_opportunity = None if published_duplicate else opportunity
    values = {
        'collection_run': run,
        'opportunity': linked_opportunity,
        'official_source_url': observation['official_website'],
        'official_application_url': observation['application_url'],
        'source_title': observation['title'][:500],
        'normalized_title': observation['normalized_title'],
        'normalized_organization': observation['normalized_organization'],
        'normalized_deadline': observation['application_deadline'],
        'source_payload': observation['payload'],
        'content_hash': observation['content_hash'],
        'identity_fingerprint': observation['identity_fingerprint'],
        'similarity_fingerprint': observation['similarity_fingerprint'],
        'source_status': 'AVAILABLE',
        'verification_status': (
            'EXPIRED' if observation['status'] == 'EXPIRED' else 'NEEDS_REVIEW'
        ),
        'verified_at': None,
        'verified_by': None,
        'last_seen_at': now,
        'last_changed_at': now,
    }
    if duplicate:
        values['source_payload'] = {
            **observation['payload'],
            'possible_duplicate': True,
        }

    record_created = record is None
    if record_created:
        record = OpportunitySourceRecord.objects.create(
            source=source,
            source_record_key=observation['key'][:500],
            eligibility_scope=(
                linked_opportunity.eligibility_scope
                if linked_opportunity else 'UNSPECIFIED'
            ),
            eligible_nationalities=(
                linked_opportunity.eligible_nationalities
                if linked_opportunity else []
            ),
            excluded_nationalities=(
                linked_opportunity.excluded_nationalities
                if linked_opportunity else []
            ),
            eligibility_notes=(
                linked_opportunity.eligibility_notes
                if linked_opportunity else ''
            ),
            **values,
        )
    else:
        for field, value in values.items():
            setattr(record, field, value)
        if linked_opportunity:
            record.eligibility_scope = linked_opportunity.eligibility_scope
            record.eligible_nationalities = linked_opportunity.eligible_nationalities
            record.excluded_nationalities = linked_opportunity.excluded_nationalities
            record.eligibility_notes = linked_opportunity.eligibility_notes
        record.save()

    return ('created' if record_created else 'updated'), duplicate


def collect_opportunity_source(
    source,
    *,
    trigger_type='MANUAL',
    allow_inactive=False,
):
    run = start_collection_run(
        source,
        trigger_type=trigger_type,
        collector_version=COLLECTOR_VERSION,
    )
    if run.status == 'CANCELLED':
        return run

    config = source.collection_config or {}
    errors = {}
    detail_failures = []
    try:
        if not source.is_active and not (
            allow_inactive and trigger_type == 'MANUAL'
        ):
            raise CollectionError('source_inactive')
        if config.get('target') != 'opportunity':
            raise CollectionError('source_not_configured_for_opportunities')
        if source.collection_method not in ('RSS', 'API', 'STRUCTURED_DATA', 'PERMITTED_HTML'):
            raise CollectionError('collection_method_not_supported')
        if config.get('category', 'OTHER') not in dict(Opportunity.CATEGORY_CHOICES):
            raise CollectionError('invalid_source_configuration')

        feed_url = config.get('feed_url') or source.base_url
        robots_parser = None
        if source.collection_method == 'PERMITTED_HTML':
            robots_parser = _load_robots_parser(source, feed_url)
        if not _robots_allowed(source, feed_url, robots_parser):
            raise CollectionError('robots_disallowed')
        content = _fetch_https(feed_url)

        if source.collection_method == 'RSS':
            items = _parse_rss(content)
        elif source.collection_method == 'PERMITTED_HTML':
            if config.get('adapter') != 'euraxess_jobs':
                raise CollectionError('unsupported_html_adapter')
            items = _parse_euraxess_jobs(
                content,
                source,
                config,
                detail_failures,
                robots_parser,
            )
        else:
            items = _parse_json_feed(content, config)

        with transaction.atomic():
            run.error_count += len(detail_failures)
            for error_code in detail_failures:
                errors[error_code] = errors.get(error_code, 0) + 1
            for item in items:
                run.records_seen += 1
                try:
                    observation = _map_item(item, source, config)
                    action, duplicate = _store_observation(
                        source,
                        run,
                        observation,
                        timezone.now(),
                    )
                except CollectionError as error:
                    run.records_rejected += 1
                    run.error_count += 1
                    errors[error.code] = errors.get(error.code, 0) + 1
                    continue
                except (ValueError, ValidationError):
                    run.records_rejected += 1
                    run.error_count += 1
                    errors['invalid_source_record'] = errors.get(
                        'invalid_source_record',
                        0,
                    ) + 1
                    continue

                if action == 'created':
                    run.records_created += 1
                elif action == 'updated':
                    run.records_updated += 1
                else:
                    run.records_unchanged += 1
                if duplicate:
                    run.records_flagged_duplicate += 1

            run.status = 'PARTIAL' if run.error_count else 'SUCCEEDED'
            run.finished_at = timezone.now()
            run.error_summary = errors
            run.save()

        source.last_success_at = run.finished_at
        if run.status == 'PARTIAL':
            source.last_failure_at = run.finished_at
            source.last_error_code = 'partial_collection'
            source.last_error_message = 'Some source records could not be collected.'
            source.reliability_status = 'DEGRADED'
        else:
            source.last_failure_at = None
            source.last_error_code = ''
            source.last_error_message = ''
            source.reliability_status = 'HEALTHY'
        source.save(update_fields=[
            'last_success_at',
            'last_failure_at',
            'last_error_code',
            'last_error_message',
            'reliability_status',
            'updated_at',
        ])
    except CollectionError as error:
        run.status = 'FAILED'
        run.finished_at = timezone.now()
        run.error_count += 1
        run.error_summary = {'error_code': error.code}
        run.save()
        source.last_failure_at = run.finished_at
        source.last_error_code = error.code
        source.last_error_message = error.code
        source.reliability_status = 'FAILING'
        source.save(update_fields=[
            'last_failure_at',
            'last_error_code',
            'last_error_message',
            'reliability_status',
            'updated_at',
        ])
    except DatabaseError:
        run.status = 'FAILED'
        run.finished_at = timezone.now()
        run.error_count += 1
        run.error_summary = {'error_code': 'database_error'}
        run.save()
        raise

    return run
