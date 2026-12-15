import hashlib
import html
import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.scholarships.models import Scholarship

from ..models import (
    Opportunity,
    OpportunitySource,
    TelegramAnnouncementDraft,
    TelegramSubmissionEvent,
)


MAX_SEARCH_RESULTS = 8
MAX_SEARCH_RESPONSE_BYTES = 512 * 1024
PROCESSING_LEASE_MINUTES = 10
SEARCH_TIMEOUT_SECONDS = 8
HTTP_URL_VALIDATOR = URLValidator(schemes=['http', 'https'])

CATEGORY_KEYWORDS = (
    ('SCHOLARSHIP', ('scholarship', 'bursary')),
    ('INTERNSHIP', ('internship', 'intern')),
    ('FELLOWSHIP', ('fellowship',)),
    ('RESEARCH_GRANT', ('research grant', 'research funding')),
    ('GRANT', ('grant',)),
    ('TRAINING', ('training', 'course', 'bootcamp')),
    ('COMPETITION', ('competition', 'contest', 'challenge')),
    ('EXCHANGE_PROGRAM', ('exchange program', 'exchange programme')),
    ('CONFERENCE', ('conference', 'summit')),
    ('VOLUNTEERING', ('volunteer', 'volunteering')),
    ('JOB', ('job vacancy', 'job opening', 'position', 'hiring', 'career')),
)

class OfficialSearchError(Exception):
    """Raised when the configured official web-search provider is unavailable."""


def _clean_line(value):
    value = re.sub(r'<[^>]+>', ' ', html.unescape(value))
    return re.sub(r'\s+', ' ', value).strip(' \t\r\n•*-|')


def _parse_date(value):
    if not value:
        return None
    candidates = re.findall(
        r'\b(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[A-Za-z]+\s+\d{4}|'
        r'[A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}/\d{1,2}/\d{4})\b',
        value,
    )
    for candidate in candidates:
        for date_format in (
            '%Y-%m-%d',
            '%d %B %Y',
            '%d %b %Y',
            '%B %d, %Y',
            '%B %d %Y',
            '%b %d, %Y',
            '%b %d %Y',
            '%d/%m/%Y',
        ):
            try:
                return datetime.strptime(candidate, date_format).date().isoformat()
            except ValueError:
                continue
    return None


def _line_value(lines, patterns):
    for line in lines:
        for pattern in patterns:
            match = re.match(pattern, line, flags=re.IGNORECASE)
            if match:
                value = _clean_line(match.group(1))
                if value:
                    return value
    return None


def _message_urls(message_text, entities=None):
    values = re.findall(r'https?://[^\s<>()\]]+', message_text, re.IGNORECASE)
    for entity in entities or []:
        if not isinstance(entity, dict):
            continue
        url = entity.get('url')
        if entity.get('type') == 'text_link' and isinstance(url, str):
            values.append(url)
    normalized = []
    seen = set()
    for value in values:
        value = value.rstrip('.,!?;:')
        if value in seen or len(value) > 2000:
            continue
        try:
            parts = urlsplit(value)
            port = parts.port
            HTTP_URL_VALIDATOR(value)
        except (ValueError, ValidationError):
            continue
        if (
            parts.scheme not in ('http', 'https')
            or not parts.hostname
            or parts.username
            or parts.password
            or (port is not None and not 1 <= port <= 65535)
        ):
            continue
        seen.add(value)
        normalized.append(value)
    return normalized


def _is_telegram_url(url):
    host = (urlsplit(url).hostname or '').casefold().rstrip('.')
    return host in ('t.me', 'telegram.me', 'telegram.org') or host.endswith(
        ('.t.me', '.telegram.me', '.telegram.org')
    )


def missing_information(data):
    return [
        key for key in (
            'title',
            'category',
            'organization',
            'country',
            'audience',
            'benefits',
            'application_deadline',
            'application_url',
            'eligibility',
            'description',
            'required_documents',
        )
        if not data.get(key)
    ]


def extract_opportunity_data(message_text, entities=None):
    """Extract only explicit values from a Telegram message; unknowns stay null."""
    lines = [_clean_line(line) for line in message_text.splitlines()]
    lines = [line for line in lines if line]
    title = next(
        (
            line[:300]
            for line in lines
            if not line.lower().startswith(('http://', 'https://'))
        ),
        None,
    )
    lowered_text = message_text.casefold()
    category = next(
        (
            category
            for category, keywords in CATEGORY_KEYWORDS
            if any(keyword in lowered_text for keyword in keywords)
        ),
        None,
    )
    deadline_line = next(
        (
            line
            for line in lines
            if re.search(r'\b(deadline|apply by|applications close|closing date)\b', line, re.I)
        ),
        '',
    )
    date_value = _parse_date(deadline_line)
    if not date_value:
        date_value = _parse_date(message_text)

    links = _message_urls(message_text, entities)
    application_url = next(
        (link for link in links if not _is_telegram_url(link)),
        None,
    )

    benefits = _line_value(
        lines,
        (r'(?:benefits?|funding|what(?:\'s| is) included)\s*[:\-]\s*(.+)',),
    )
    eligibility = _line_value(
        lines,
        (
            r'(?:eligibility|eligible applicants?|requirements?)\s*[:\-]\s*(.+)',
            r'(?:who can apply)\s*[:\-]\s*(.+)',
        ),
    )
    country = _line_value(
        lines,
        (r'(?:eligible countries|country|location)\s*[:\-]\s*(.+)',),
    )
    audience = _line_value(
        lines,
        (r'(?:target audience|study level|level)\s*[:\-]\s*(.+)',),
    )
    organization = _line_value(
        lines,
        (
            r'(?:organization|organisation|provider|offered by|provided by|host)\s*[:\-]\s*(.+)',
        ),
    )
    document_line = _line_value(
        lines,
        (r'(?:required documents?|documents required)\s*[:\-]\s*(.+)',),
    )
    description = message_text.strip() or None

    data = {
        'title': title,
        'category': category,
        'organization': organization,
        'country': country,
        'audience': audience,
        'benefits': benefits,
        'eligibility': eligibility,
        'application_deadline': date_value,
        'application_url': application_url,
        'description': description,
        'required_documents': (
            [part.strip() for part in re.split(r'[,;]', document_line) if part.strip()]
            if document_line else None
        ),
    }
    return data, missing_information(data)


def _normalized_host(url):
    host = (urlsplit(url).hostname or '').casefold().removeprefix('www.')
    return host


def _source_matches_host(source, result_host):
    source_host = _normalized_host(source.base_url)
    return bool(
        source_host
        and result_host
        and (
            result_host == source_host
            or result_host.endswith(f'.{source_host}')
        )
    )


def _registered_source_for_url(url):
    host = _normalized_host(url)
    if not host:
        return None
    for source in OpportunitySource.objects.filter(is_active=True).only(
        'id', 'name', 'base_url'
    ):
        if _source_matches_host(source, host):
            return source
    return None


def _official_domain_hint(host):
    host = host.casefold()
    return (
        host.endswith('.gov')
        or '.gov.' in host
        or host.endswith('.edu')
        or '.edu.' in host
        or host.endswith('.int')
    )


def search_official_sources(title, organization=None):
    """Search Brave and return bounded public result snippets for admin review."""
    api_key = getattr(settings, 'TELEGRAM_SEARCH_API_KEY', '')
    if not api_key:
        raise OfficialSearchError(
            'Official web search is not configured. Set TELEGRAM_SEARCH_API_KEY.'
        )
    query = ' '.join(
        part for part in (title, organization, 'official opportunity application')
        if part
    )[:300]
    url = 'https://api.search.brave.com/res/v1/web/search?' + urlencode({
        'q': query,
        'count': MAX_SEARCH_RESULTS,
        'safesearch': 'moderate',
    })
    request = Request(
        url,
        headers={
            'Accept': 'application/json',
            'X-Subscription-Token': api_key,
            'User-Agent': 'GoferExamOpportunityReview/1.0',
        },
    )
    try:
        with urlopen(request, timeout=SEARCH_TIMEOUT_SECONDS) as response:
            payload = response.read(MAX_SEARCH_RESPONSE_BYTES + 1)
        if len(payload) > MAX_SEARCH_RESPONSE_BYTES:
            raise OfficialSearchError('The official-search response exceeded its size limit.')
        body = json.loads(payload.decode('utf-8'))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise OfficialSearchError(
            'The official web-search provider could not be reached.'
        ) from error

    if not isinstance(body, dict) or not isinstance(body.get('web'), dict):
        raise OfficialSearchError('The official-search provider returned an invalid response.')
    results = body['web'].get('results', [])
    if not isinstance(results, list):
        raise OfficialSearchError('The official-search provider returned an invalid response.')

    candidates = []
    for item in results[:MAX_SEARCH_RESULTS]:
        if not isinstance(item, dict):
            continue
        result_url = item.get('url')
        try:
            parts = urlsplit(result_url) if isinstance(result_url, str) else None
        except ValueError:
            continue
        if (
            not parts
            or parts.scheme != 'https'
            or not parts.hostname
            or parts.username
            or parts.password
            or len(result_url) > 2000
        ):
            continue
        source = _registered_source_for_url(result_url)
        candidates.append({
            'title': _clean_line(str(item.get('title', '')))[:300],
            'url': result_url,
            'snippet': _clean_line(str(item.get('description', '')))[:1000],
            'registered_source_id': str(source.pk) if source else None,
            'registered_source_name': source.name if source else None,
            'official_domain_hint': _official_domain_hint(parts.hostname),
        })

    candidates.sort(
        key=lambda item: (
            item['registered_source_id'] is not None,
            item['official_domain_hint'],
        ),
        reverse=True,
    )
    return candidates


def _find_duplicate(
    extracted_data,
    *,
    exclude_opportunity_id=None,
    exclude_scholarship_id=None,
):
    title = extracted_data.get('title')
    organization = extracted_data.get('organization')
    if not title:
        return None, None
    application_url = extracted_data.get('application_url')
    if extracted_data.get('category') == 'SCHOLARSHIP':
        identity = Q(name__iexact=title)
        if organization:
            identity &= Q(provider__iexact=organization)
        if application_url:
            identity |= Q(application_url__iexact=application_url)
        duplicate = Scholarship.objects.filter(identity)
        if exclude_scholarship_id:
            duplicate = duplicate.exclude(pk=exclude_scholarship_id)
        return None, duplicate.order_by('-created_at').first()
    identity = Q(title__iexact=title)
    if organization:
        identity &= Q(organization__iexact=organization)
    if application_url:
        identity |= Q(application_url__iexact=application_url)
    duplicate = Opportunity.objects.filter(identity)
    if exclude_opportunity_id:
        duplicate = duplicate.exclude(pk=exclude_opportunity_id)
    return duplicate.order_by('-created_at').first(), None


def _field_comparisons(data, candidates):
    combined = ' '.join(
        f"{item['title']} {item['snippet']}" for item in candidates
    ).casefold()
    checks = {}
    values = {
        'title': data.get('title'),
        'organization': data.get('organization'),
        'deadline': data.get('application_deadline'),
        'eligibility': data.get('eligibility'),
        'benefits': data.get('benefits'),
    }
    official_deadline = _parse_date(combined)
    for name, value in values.items():
        if not value:
            checks[name] = 'UNKNOWN'
            continue
        if name == 'deadline':
            checks[name] = (
                'MATCH'
                if official_deadline == value
                else 'CONFLICT'
                if official_deadline
                else 'NOT_FOUND'
            )
            continue
        normalized = re.sub(r'\s+', ' ', str(value)).casefold()
        if normalized in combined:
            checks[name] = 'MATCH'
        else:
            tokens = {
                token for token in re.findall(r'[a-z0-9]{3,}', normalized)
            }
            evidence_tokens = set(re.findall(r'[a-z0-9]{3,}', combined))
            checks[name] = (
                'MATCH'
                if tokens and len(tokens & evidence_tokens) / len(tokens) >= 0.8
                else 'NOT_FOUND'
            )
    application_url = data.get('application_url')
    if not application_url:
        checks['application_url'] = 'UNKNOWN'
    elif any(
        application_url.casefold() == item['url'].casefold()
        for item in candidates
    ):
        checks['application_url'] = 'MATCH'
    else:
        checks['application_url'] = 'NOT_FOUND'
    if re.search(r'\b(closed|expired|applications? (?:have )?ended|no longer accepting)\b', combined):
        checks['active_status'] = 'CONFLICT'
    elif re.search(r'\b(open|accepting applications|applications? are open)\b', combined):
        checks['active_status'] = 'MATCH'
    else:
        checks['active_status'] = 'UNKNOWN'
    return checks


def _record_event(submission, action, *, actor=None, details=None):
    return TelegramSubmissionEvent.objects.create(
        submission=submission,
        action=action,
        actor=actor,
        details=details or {},
    )


def process_submission(submission_id, *, force=False):
    """Extract and search one submission without trusting Telegram as proof."""
    now = timezone.now()
    with transaction.atomic():
        submission = TelegramAnnouncementDraft.objects.select_for_update().get(
            pk=submission_id
        )
        if submission.status in ('PUBLISHED', 'REJECTED', 'DISMISSED'):
            return submission
        if (
            not force
            and submission.processing_status == 'RUNNING'
            and submission.processing_started_at
            and submission.processing_started_at
            > now - timedelta(minutes=PROCESSING_LEASE_MINUTES)
        ):
            return submission
        message_snapshot = submission.message_text
        extracted_data = submission.extracted_data
        if not isinstance(extracted_data, dict) or not extracted_data:
            extracted_data, _ = extract_opportunity_data(
                message_snapshot,
                submission.message_metadata.get('entities', []),
            )
        extracted_missing_information = missing_information(extracted_data)
        submission.extracted_data = extracted_data
        submission.missing_information = extracted_missing_information
        submission.processing_status = 'RUNNING'
        submission.processing_started_at = now
        submission.last_processing_error = ''
        submission.save(update_fields=(
            'extracted_data',
            'missing_information',
            'processing_status',
            'processing_started_at',
            'last_processing_error',
            'updated_at',
        ))
        _record_event(
            submission,
            'RETRY_STARTED' if force else 'EXTRACTED',
            details={'missing_information': extracted_missing_information},
        )

    duplicate_opportunity, duplicate_scholarship = _find_duplicate(
        extracted_data,
        exclude_opportunity_id=submission.opportunity_id,
        exclude_scholarship_id=submission.scholarship_id,
    )
    if not extracted_data.get('title'):
        candidates = []
        search_error = None
    else:
        try:
            candidates = search_official_sources(
                extracted_data['title'],
                extracted_data.get('organization'),
            )
            search_error = None
        except OfficialSearchError as error:
            candidates = []
            search_error = str(error)

    today = timezone.localdate()
    deadline = extracted_data.get('application_deadline')
    is_expired = bool(deadline and date.fromisoformat(deadline) < today)
    if duplicate_opportunity or duplicate_scholarship:
        verification_status = 'DUPLICATE'
    elif is_expired:
        verification_status = 'EXPIRED'
    elif search_error:
        verification_status = 'SOURCE_UNAVAILABLE'
    elif candidates:
        verification_status = 'NEEDS_REVIEW'
    else:
        verification_status = 'UNVERIFIED'

    evidence = [
        {
            **candidate,
            'field_comparisons': _field_comparisons(extracted_data, [candidate]),
        }
        for candidate in candidates
    ]
    with transaction.atomic():
        submission = TelegramAnnouncementDraft.objects.select_for_update().get(
            pk=submission_id
        )
        if submission.message_text != message_snapshot:
            submission.processing_status = 'PENDING'
            submission.processing_started_at = None
            submission.save(update_fields=(
                'processing_status',
                'processing_started_at',
                'updated_at',
            ))
            return submission
        submission.duplicate_opportunity = duplicate_opportunity
        submission.duplicate_scholarship = duplicate_scholarship
        submission.verification_status = verification_status
        submission.verification_evidence = evidence
        submission.processing_status = 'FAILED' if search_error else 'SUCCEEDED'
        submission.processed_at = timezone.now()
        submission.last_processing_error = search_error or ''
        submission.save(update_fields=(
            'duplicate_opportunity',
            'duplicate_scholarship',
            'verification_status',
            'verification_evidence',
            'processing_status',
            'processed_at',
            'last_processing_error',
            'updated_at',
        ))
        _record_event(
            submission,
            'PROCESSING_FAILED' if search_error else 'SEARCHED',
            details={
                'verification_status': verification_status,
                'candidate_count': len(evidence),
                'duplicate_opportunity_id': (
                    str(duplicate_opportunity.pk) if duplicate_opportunity else None
                ),
                'duplicate_scholarship_id': (
                    str(duplicate_scholarship.pk) if duplicate_scholarship else None
                ),
                'error': search_error or '',
            },
        )
    return submission


def find_active_official_source(url):
    if not url or urlsplit(url).scheme != 'https':
        return None
    return _registered_source_for_url(url)


def fingerprint(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()
