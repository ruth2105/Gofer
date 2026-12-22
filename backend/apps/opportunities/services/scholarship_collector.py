"""Conservative collectors for configured scholarship RSS and JSON feeds."""

import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.opportunities.models import (
    OpportunitySourceRecord,
)

from .collection_runs import start_collection_run


COLLECTOR_VERSION = '1.1'
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_FEED_RECORDS = 200
MAX_RESOLVED_ADDRESSES = 2
USER_AGENT = 'GoferExamScholarshipCollector/1.0'
OPTIONAL_FIELD_MAP = {
    'provider_field': 'provider',
    'destination_field': 'destination',
    'eligibility_field': 'eligibility',
    'eligible_nationalities_field': 'eligible_nationalities',
    'excluded_nationalities_field': 'excluded_nationalities',
    'residence_eligibility_field': 'residence_eligibility',
    'eligible_residence_countries_field': 'eligible_residence_countries',
    'excluded_residence_countries_field': 'excluded_residence_countries',
    'degree_level_field': 'degree_level',
    'study_fields_field': 'study_fields',
    'funding_type_field': 'funding_type',
    'required_documents_field': 'required_documents',
    'required_english_tests_field': 'required_english_tests',
    'english_score_requirements_field': 'english_score_requirements',
    'application_open_date_field': 'application_open_date',
    'study_start_date_field': 'study_start_date',
    'monthly_stipend_field': 'monthly_stipend',
    'stipend_currency_field': 'stipend_currency',
    'tuition_coverage_percent_field': 'tuition_coverage_percent',
    'benefits_field': 'benefits',
    'accommodation_provided_field': 'accommodation_provided',
    'travel_support_field': 'travel_support',
    'health_insurance_field': 'health_insurance',
    'application_fee_field': 'application_fee',
    'application_fee_currency_field': 'application_fee_currency',
    'scholarship_type_field': 'scholarship_type',
    'program_type_field': 'program_type',
    'provider_type_field': 'provider_type',
    'amount_field': 'amount',
    'amount_type_field': 'amount_type',
    'nationality_eligibility_field': 'nationality_eligibility',
    'required_gpa_field': 'required_gpa',
    'required_skills_field': 'required_skills',
    'minimum_age_field': 'minimum_age',
    'maximum_age_field': 'maximum_age',
    'minimum_work_experience_years_field': 'minimum_work_experience_years',
    'application_status_field': 'application_status',
}


class CollectionError(Exception):
    """A safe, non-sensitive collection failure with a stable error code."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, address, *, timeout):
        super().__init__(
            host,
            port=443,
            timeout=timeout,
            context=ssl.create_default_context(),
        )
        self.address = address

    def connect(self):
        sock = socket.create_connection(
            (self.address, self.port),
            self.timeout,
        )
        self.sock = self._context.wrap_socket(
            sock,
            server_hostname=self.host.encode('idna').decode('ascii'),
        )


def _resolve_public_addresses(host):
    try:
        addresses = {
            result[4][0].split('%', 1)[0]
            for result in socket.getaddrinfo(
                host,
                443,
                type=socket.SOCK_STREAM,
            )
        }
    except (OSError, socket.gaierror) as error:
        raise CollectionError('source_host_unavailable') from error

    if not addresses:
        raise CollectionError('source_host_unavailable')

    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise CollectionError('unsafe_source_address')

    return sorted(addresses)[:MAX_RESOLVED_ADDRESSES]


def _fetch_https(url, *, allow_missing=False):
    parsed = urlsplit(url)
    try:
        port = parsed.port
    except ValueError as error:
        raise CollectionError('unsafe_source_url') from error
    if (
        parsed.scheme.lower() != 'https'
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or port not in (None, 443)
    ):
        raise CollectionError('unsafe_source_url')

    host = parsed.hostname.encode('idna').decode('ascii')
    addresses = _resolve_public_addresses(host)
    path = urlunsplit(('', '', parsed.path or '/', parsed.query, ''))
    headers = {
        'Accept': (
            'application/rss+xml, application/atom+xml, '
            'application/feed+json, application/json, application/xml, text/xml'
        ),
        'User-Agent': USER_AGENT,
        'Connection': 'close',
    }

    last_error = None
    for address in addresses:
        connection = _PinnedHTTPSConnection(
            host,
            address,
            timeout=3,
        )
        try:
            connection.request(
                'GET',
                path,
                headers={
                    **headers,
                    'Host': f'[{host}]' if ':' in host else host,
                },
            )
            response = connection.getresponse()
            if allow_missing and response.status in (404, 410):
                return b''
            if response.status < 200 or response.status >= 300:
                raise CollectionError('source_http_error')

            content_length = response.getheader('Content-Length')
            if content_length:
                try:
                    if int(content_length) > MAX_RESPONSE_BYTES:
                        raise CollectionError('source_response_too_large')
                except ValueError as error:
                    raise CollectionError('invalid_content_length') from error

            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise CollectionError('source_response_too_large')
            return body
        except CollectionError:
            raise
        except (OSError, http.client.HTTPException, ssl.SSLError) as error:
            last_error = error
        finally:
            connection.close()

    raise CollectionError('source_unreachable') from last_error


def _load_robots_parser(source, feed_url):
    feed = urlsplit(feed_url)
    robots_url = source.robots_url or urlunsplit((
        feed.scheme,
        feed.netloc,
        '/robots.txt',
        '',
        '',
    ))
    robots = RobotFileParser()
    robots.set_url(robots_url)
    content = _fetch_https(robots_url, allow_missing=True)
    robots.parse(content.decode('utf-8', errors='replace').splitlines())
    return robots


def _robots_allowed(source, feed_url, robots_parser=None):
    robots = robots_parser or _load_robots_parser(source, feed_url)
    return robots.can_fetch(USER_AGENT, feed_url)


def _xml_item_fields(element):
    fields = {}
    for child in list(element):
        key = child.tag.rsplit('}', 1)[-1].lower()
        text = child.attrib.get('href') or ''.join(child.itertext()).strip()
        value = text
        if key == 'category':
            value = {
                'domain': child.attrib.get('domain', ''),
                'value': text,
            }
        if value:
            if key in fields:
                if not isinstance(fields[key], list):
                    fields[key] = [fields[key]]
                fields[key].append(value)
            else:
                fields[key] = value[:10000] if isinstance(value, str) else value
    return fields


def _parse_rss(content):
    if b'<!DOCTYPE' in content.upper() or b'<!ENTITY' in content.upper():
        raise CollectionError('unsafe_xml_content')
    try:
        root = ET.fromstring(content)
    except ET.ParseError as error:
        raise CollectionError('invalid_rss_document') from error

    items = [
        _xml_item_fields(element)
        for element in root.iter()
        if element.tag.rsplit('}', 1)[-1].lower() in ('item', 'entry')
    ]
    if len(items) > MAX_FEED_RECORDS:
        raise CollectionError('too_many_source_records')
    return items


def _get_path(item, dotted_path):
    value = item
    for part in dotted_path.split('.'):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _parse_json_feed(content, config):
    try:
        document = json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CollectionError('invalid_json_document') from error

    items_path = config.get('items_path', 'items')
    items = _get_path(document, items_path) if items_path else document
    if not isinstance(items, list):
        raise CollectionError('invalid_json_items')
    if len(items) > MAX_FEED_RECORDS:
        raise CollectionError('too_many_source_records')
    return items


def _as_text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    return ''


def _parse_deadline(value):
    text = _as_text(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass

    for date_format in ('%B %d, %Y', '%B %d %Y', '%b %d, %Y', '%b %d %Y'):
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None


class _OfficialPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ''
        self.meta = {}
        self.headings = []
        self.links = []
        self.json_ld = []
        self.text_parts = []
        self._title_parts = None
        self._heading_tag = None
        self._heading_parts = []
        self._anchor_href = None
        self._anchor_parts = []
        self._json_ld_parts = None
        self._ignored_depth = 0
        self.sections = {}
        self._section_label = None
        self._section_text_parts = []
        self._section_list_items = []
        self._list_item_parts = None

    def _save_section(self):
        if self._section_label is None:
            return

        key = ' '.join(self._section_label.casefold().split())
        text = ' '.join(''.join(self._section_text_parts).split())
        section = self.sections.setdefault(key, {'text': '', 'items': []})
        if text:
            section['text'] = ' '.join(
                part for part in (section['text'], text) if part
            )
        section['items'].extend(self._section_list_items)
        self._section_label = None
        self._section_text_parts = []
        self._section_list_items = []
        self._list_item_parts = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in ('script', 'style'):
            self._ignored_depth += 1
        if tag == 'meta':
            key = (
                attributes.get('name')
                or attributes.get('property')
                or ''
            ).strip().lower()
            content = attributes.get('content', '').strip()
            if key and content:
                self.meta[key] = content
        elif tag == 'title':
            self._title_parts = []
        elif tag in ('h1', 'h2', 'h3', 'h4'):
            self._save_section()
            self._heading_tag = tag
            self._heading_parts = []
        elif tag == 'a':
            self._anchor_href = attributes.get('href', '')
            self._anchor_parts = []
        elif tag == 'li' and self._section_label is not None:
            self._list_item_parts = []
        elif (
            tag == 'script'
            and attributes.get('type', '').lower() == 'application/ld+json'
        ):
            self._json_ld_parts = []

    def handle_data(self, data):
        if not self._ignored_depth:
            self.text_parts.append(data)
            if self._section_label is not None:
                self._section_text_parts.append(data)
                if self._list_item_parts is not None:
                    self._list_item_parts.append(data)
        if self._title_parts is not None:
            self._title_parts.append(data)
        if self._heading_tag is not None:
            self._heading_parts.append(data)
        if self._anchor_href is not None:
            self._anchor_parts.append(data)
        if self._json_ld_parts is not None:
            self._json_ld_parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'title' and self._title_parts is not None:
            self.title = ' '.join(''.join(self._title_parts).split())
            self._title_parts = None
        elif tag == self._heading_tag and self._heading_tag is not None:
            heading = ' '.join(''.join(self._heading_parts).split())
            if heading:
                self.headings.append((self._heading_tag, heading))
                self._section_label = heading
                self._section_text_parts = []
                self._section_list_items = []
            self._heading_tag = None
            self._heading_parts = []
        elif tag == 'li' and self._list_item_parts is not None:
            item = ' '.join(''.join(self._list_item_parts).split())
            if item:
                self._section_list_items.append(item)
            self._list_item_parts = None
        elif tag == 'a' and self._anchor_href is not None:
            text = ' '.join(''.join(self._anchor_parts).split())
            self.links.append((self._anchor_href.strip(), text))
            self._anchor_href = None
            self._anchor_parts = []
        elif tag == 'script' and self._json_ld_parts is not None:
            self.json_ld.append(''.join(self._json_ld_parts))
            self._json_ld_parts = None
        if tag in ('script', 'style') and self._ignored_depth:
            self._ignored_depth -= 1


def _jsonld_application_deadline(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key.casefold() in ('applicationdeadline', 'application_deadline'):
                parsed = _parse_deadline(child)
                if parsed:
                    return parsed
            parsed = _jsonld_application_deadline(child)
            if parsed:
                return parsed
    elif isinstance(value, list):
        for child in value:
            parsed = _jsonld_application_deadline(child)
            if parsed:
                return parsed
    return None


def _parse_html_page(content, source, config):
    parser = _OfficialPageParser()
    parser.feed(content.decode('utf-8', errors='replace'))
    parser.close()
    parser._save_section()

    title_match = _as_text(config.get('html_title_contains')).casefold()
    selected_heading = next(
        (
            heading
            for _, heading in parser.headings
            if title_match and title_match in heading.casefold()
        ),
        '',
    )
    title = (
        selected_heading
        or next(
            (heading for tag, heading in parser.headings if tag == 'h1'),
            '',
        )
        or parser.meta.get('og:title', '')
        or parser.title
    )
    if not title:
        raise CollectionError('html_page_title_missing')

    page_url = config.get('feed_url') or source.base_url
    application_url = _as_text(config.get('official_application_url'))
    link_match = _as_text(config.get('application_link_contains')).casefold()
    if not application_url and link_match:
        page_host = (urlsplit(page_url).hostname or '').casefold()
        allowed_hosts = {
            host.casefold()
            for host in config.get('application_link_hosts', [])
        }
        for href, link_text in parser.links:
            candidate = urljoin(page_url, href)
            parsed_candidate = urlsplit(candidate)
            if (
                link_match in link_text.casefold()
                and parsed_candidate.scheme == 'https'
                and (parsed_candidate.hostname or '').casefold()
                in ({page_host} | allowed_hosts)
            ):
                application_url = candidate
                break

    description = (
        parser.meta.get('description')
        or parser.meta.get('og:description')
        or ''
    )
    deadline = _parse_deadline(
        parser.meta.get('applicationdeadline')
        or parser.meta.get('application_deadline')
        or parser.meta.get('scholarship:deadline')
        or parser.meta.get('deadline')
    )
    if deadline is None:
        for raw_json in parser.json_ld:
            try:
                deadline = _jsonld_application_deadline(json.loads(raw_json))
            except (TypeError, ValueError):
                continue
            if deadline:
                break

    page_text = ' '.join(' '.join(parser.text_parts).split())
    if deadline is None:
        deadline_match = re.search(
            r'\bdeadline\b.{0,200}?\b'
            r'((?:January|February|March|April|May|June|July|August|'
            r'September|October|November|December)\s+'
            r'\d{1,2},?\s+\d{4})',
            page_text,
            flags=re.IGNORECASE,
        )
        if deadline_match:
            deadline = _parse_deadline(deadline_match.group(1))

    item = {
        'id': hashlib.sha256(page_url.encode('utf-8')).hexdigest(),
        'title': title[:500],
        'url': page_url,
        'application_url': application_url,
        'description': description[:10000],
        'deadline': deadline.isoformat() if deadline else '',
        'source_page_content_hash': hashlib.sha256(
            ' '.join(' '.join(parser.text_parts).split()).encode('utf-8')
        ).hexdigest(),
    }
    for field, headings in config.get('html_section_fields', {}).items():
        values = []
        for heading in headings:
            section = parser.sections.get(
                ' '.join(heading.casefold().split()),
            )
            if not section:
                continue
            values.extend(section['items'])
            if not section['items'] and section['text']:
                values.append(section['text'])
        if values:
            item[field] = values

    page_text = page_text.casefold()
    closed_phrase = _as_text(config.get('html_closed_phrase')).casefold()
    open_phrase = _as_text(config.get('html_open_phrase')).casefold()
    if closed_phrase and closed_phrase in page_text:
        item['application_status'] = 'CLOSED'
    elif open_phrase and open_phrase in page_text:
        item['application_status'] = 'OPEN'
    return [item]


def _bounded_payload_value(value):
    if isinstance(value, str):
        return value[:10000]
    try:
        encoded = json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return None
    if len(encoded.encode('utf-8')) > 20000:
        return None
    return value


def _map_feed_item(item, source, config):
    if not isinstance(item, dict):
        raise ValueError('Feed item must be an object.')

    if source.collection_method == 'RSS':
        title = _as_text(item.get('title'))
        official_url = _as_text(
            _get_path(item, config.get('source_url_field', 'link'))
        )
        key = _as_text(
            _get_path(item, config.get('id_field', 'guid'))
            or item.get('id')
            or official_url
        )
        description = _as_text(
            _get_path(item, config.get('description_field', 'description'))
            or item.get('summary')
        )
        application_url = _as_text(
            _get_path(item, config.get('application_url_field', 'application_url'))
            or item.get('applicationurl')
        )
        deadline = _get_path(
            item,
            config.get('deadline_field', 'application_deadline'),
        ) or item.get('deadline')
    else:
        title = _as_text(_get_path(item, config.get('title_field', 'title')))
        official_url = _as_text(
            _get_path(item, config.get('source_url_field', 'url'))
        )
        key = _as_text(
            _get_path(item, config.get('id_field', 'id')) or official_url
        )
        description = _as_text(
            _get_path(item, config.get('description_field', 'description'))
        )
        application_url = _as_text(
            _get_path(item, config.get('application_url_field', 'application_url'))
        )
        deadline = _get_path(item, config.get('deadline_field', 'deadline'))

    if not title or not official_url or not key:
        raise ValueError('Feed item is missing a title, stable identifier, or source URL.')
    if len(title) > 500:
        title = title[:500]
    if urlsplit(official_url).scheme.lower() != 'https':
        raise ValueError('Source item URL must use HTTPS.')
    record_kind = config.get('record_mode', 'SCHOLARSHIP')
    if record_kind == 'PROGRAM_REFERENCE':
        application_url = ''
    elif application_url and urlsplit(application_url).scheme.lower() != 'https':
        application_url = ''

    normalized_title = ' '.join(title.casefold().split())
    normalized_organization = ' '.join(source.organization.casefold().split())
    identity = hashlib.sha256(
        f'{normalized_title}|{normalized_organization}'.encode('utf-8')
    ).hexdigest()
    similarity = hashlib.sha256(
        normalized_title.encode('utf-8')
    ).hexdigest()
    payload = {
        'title': title,
        'description': description[:10000],
        'source_url': official_url,
        'application_url': application_url,
        'deadline': _as_text(deadline)[:100],
        'record_kind': record_kind,
    }
    if item.get('source_page_content_hash'):
        payload['source_page_content_hash'] = item['source_page_content_hash']
    if source.collection_method == 'RSS':
        program_url = _get_path(
            item,
            config.get('program_url_field', ''),
        )
        if program_url:
            payload['program_url'] = _as_text(program_url)[:2000]
        categories = _get_path(
            item,
            config.get('programme_categories_field', 'category'),
        )
        if categories:
            bounded_categories = _bounded_payload_value(categories)
            if bounded_categories is not None:
                payload['catalogue_categories'] = bounded_categories
        if item.get('pubDate'):
            payload['source_published_at'] = _as_text(item['pubDate'])[:100]
    for config_key, payload_key in OPTIONAL_FIELD_MAP.items():
        field_path = config.get(config_key)
        if not field_path and source.collection_method == 'RSS':
            field_path = payload_key
        if not field_path:
            continue
        value = _get_path(item, field_path)
        if value is not None:
            bounded_value = _bounded_payload_value(value)
            if bounded_value is not None:
                payload[payload_key] = bounded_value
    if (
        source.collection_method == 'PERMITTED_HTML'
        and item.get('application_status') in ('OPEN', 'UPCOMING', 'CLOSED', 'EXPIRED')
    ):
        payload['application_status'] = item['application_status']

    source_facts = config.get('facts', {})
    if isinstance(source_facts, dict):
        for fact_key, value in source_facts.items():
            if fact_key in OPTIONAL_FIELD_MAP.values():
                bounded_value = _bounded_payload_value(value)
                if bounded_value is not None:
                    payload[fact_key] = bounded_value

    content_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8')
    ).hexdigest()

    return {
        'key': f'feed:{hashlib.sha256(key.encode("utf-8")).hexdigest()}',
        'title': title,
        'official_url': official_url,
        'application_url': application_url,
        'deadline': _parse_deadline(deadline),
        'normalized_title': normalized_title,
        'normalized_organization': normalized_organization,
        'identity_fingerprint': identity,
        'similarity_fingerprint': similarity,
        'content_hash': content_hash,
        'payload': payload,
    }


def _choice_value(value, choices, default):
    allowed = {choice[0] for choice in choices}
    normalized = _as_text(value).upper()
    return normalized if normalized in allowed else default


def _decimal_value(value):
    if value is None or value == '':
        return None
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def _list_value(value):
    return value if isinstance(value, list) else None


def _country_code_list(value):
    if not isinstance(value, list) or any(
        not isinstance(code, str)
        or len(code.strip()) != 2
        or not code.strip().isalpha()
        for code in value
    ):
        return []
    return list(dict.fromkeys(code.strip().upper() for code in value))


def _create_scholarship_draft(source, observation):
    from apps.scholarships.models import Scholarship

    payload = observation['payload']
    title = observation['title']
    description = _as_text(payload.get('description'))
    nationality_codes = _country_code_list(
        payload.get('eligible_nationalities')
    )

    deadline = observation['deadline']
    status = _choice_value(
        payload.get('application_status'),
        Scholarship.STATUS_CHOICES,
        'UNKNOWN',
    )
    if deadline and deadline < date.today():
        status = 'EXPIRED'

    funding_type = _choice_value(
        payload.get('funding_type'),
        Scholarship.FUNDING_TYPE_CHOICES,
        'UNKNOWN',
    )
    scholarship = Scholarship(
        name=title,
        description=description,
        short_description=description[:500],
        provider=_as_text(payload.get('provider')) or source.organization,
        country=_as_text(payload.get('destination'))[:100],
        type=_choice_value(
            payload.get('scholarship_type'),
            Scholarship.TYPE_CHOICES,
            'UNKNOWN',
        ),
        level=_choice_value(
            payload.get('degree_level'),
            Scholarship.LEVEL_CHOICES,
            'UNKNOWN',
        ),
        program_type=_choice_value(
            payload.get('program_type'),
            Scholarship.PROGRAM_TYPE_CHOICES,
            'UNKNOWN',
        ),
        provider_type=_choice_value(
            payload.get('provider_type'),
            Scholarship.PROVIDER_TYPE_CHOICES,
            'UNKNOWN',
        ),
        funding_type=funding_type,
        amount=_decimal_value(payload.get('amount')),
        amount_type=_as_text(payload.get('amount_type'))[:50],
        tuition_coverage_percent=_decimal_value(
            payload.get('tuition_coverage_percent')
        ),
        monthly_stipend_amount=_decimal_value(
            payload.get('monthly_stipend')
        ),
        stipend_currency=_as_text(payload.get('stipend_currency')).upper()[:3],
        accommodation_provided=payload.get('accommodation_provided')
        if isinstance(payload.get('accommodation_provided'), bool)
        else None,
        travel_support=payload.get('travel_support')
        if isinstance(payload.get('travel_support'), bool)
        else None,
        health_insurance=payload.get('health_insurance')
        if isinstance(payload.get('health_insurance'), bool)
        else None,
        application_fee=_decimal_value(payload.get('application_fee')),
        application_fee_currency=_as_text(
            payload.get('application_fee_currency')
        ).upper()[:3],
        required_gpa=_decimal_value(payload.get('required_gpa')),
        minimum_work_experience_years=payload.get(
            'minimum_work_experience_years'
        ) if type(payload.get('minimum_work_experience_years')) is int else None,
        minimum_age=payload.get('minimum_age')
        if type(payload.get('minimum_age')) is int
        else None,
        maximum_age=payload.get('maximum_age')
        if type(payload.get('maximum_age')) is int
        else None,
        required_english_tests=_list_value(
            payload.get('required_english_tests')
        ),
        english_score_requirements=(
            payload.get('english_score_requirements')
            if isinstance(payload.get('english_score_requirements'), dict)
            else None
        ),
        fields=_list_value(payload.get('study_fields')),
        required_skills=_list_value(payload.get('required_skills')),
        eligibility=_list_value(payload.get('eligibility')),
        target_countries=nationality_codes,
        nationality_eligibility=_choice_value(
            payload.get('nationality_eligibility'),
            Scholarship.NATIONALITY_ELIGIBILITY_CHOICES,
            'SPECIFIC' if nationality_codes else 'NOT_CONFIRMED',
        ),
        excluded_countries=_country_code_list(
            payload.get('excluded_nationalities')
        ),
        residence_eligibility=_choice_value(
            payload.get('residence_eligibility'),
            Scholarship.RESIDENCE_ELIGIBILITY_CHOICES,
            'NOT_CONFIRMED',
        ),
        eligible_residence_countries=_country_code_list(
            payload.get('eligible_residence_countries')
        ),
        excluded_residence_countries=_country_code_list(
            payload.get('excluded_residence_countries')
        ),
        application_open_date=_parse_deadline(
            payload.get('application_open_date')
        ),
        application_deadline=deadline,
        study_start_date=_parse_deadline(payload.get('study_start_date')),
        duration=_as_text(payload.get('duration'))[:100],
        application_url=observation['application_url'],
        documents_required=_list_value(payload.get('required_documents')),
        status=status,
        benefits=_list_value(payload.get('benefits')),
        website_url=observation['official_url'],
        is_published=False,
    )
    scholarship.full_clean(exclude=['slug'])
    scholarship.save()
    return scholarship


def _set_record_scholarship(source, record, observation, duplicate):
    is_program_reference = (
        observation['payload'].get('record_kind') == 'PROGRAM_REFERENCE'
    )
    if record.scholarship_id and is_program_reference:
        record.scholarship.is_published = False
        record.scholarship.save(update_fields=['is_published', 'updated_at'])
        record.scholarship = None
    elif not record.scholarship_id and not is_program_reference and not duplicate:
        record.scholarship = _create_scholarship_draft(source, observation)


def _set_linked_scholarship_state(record, status):
    if not record.scholarship_id:
        return
    scholarship = record.scholarship
    scholarship.is_published = False
    scholarship.status = status
    scholarship.save(update_fields=['is_published', 'status', 'updated_at'])


def _store_observation(source, run, observation, now):
    from apps.scholarships.models import Scholarship

    duplicate = OpportunitySourceRecord.objects.filter(
        Q(identity_fingerprint=observation['identity_fingerprint'])
        | Q(similarity_fingerprint=observation['similarity_fingerprint'])
    ).exclude(source=source).exists()
    if duplicate:
        observation['payload']['possible_duplicate'] = True

    with transaction.atomic():
        record = OpportunitySourceRecord.objects.select_for_update().filter(
            source=source,
            source_record_key=observation['key'],
        ).first()
        if record is None:
            expired = bool(
                observation['deadline']
                and observation['deadline'] < date.today()
            )
            record = OpportunitySourceRecord.objects.create(
                source=source,
                collection_run=run,
                source_record_key=observation['key'],
                official_source_url=observation['official_url'],
                official_application_url=observation['application_url'],
                source_title=observation['title'],
                normalized_title=observation['normalized_title'],
                normalized_organization=observation['normalized_organization'],
                normalized_deadline=observation['deadline'],
                source_payload=observation['payload'],
                content_hash=observation['content_hash'],
                identity_fingerprint=observation['identity_fingerprint'],
                similarity_fingerprint=observation['similarity_fingerprint'],
                verification_status='EXPIRED' if expired else 'NEEDS_REVIEW',
                last_changed_at=now,
            )
            _set_record_scholarship(source, record, observation, duplicate)
            if record.scholarship_id:
                record.save(update_fields=['scholarship', 'updated_at'])
            return 'created', duplicate

        if record.content_hash == observation['content_hash']:
            expired = bool(
                observation['deadline']
                and observation['deadline'] < date.today()
            )
            record.collection_run = run
            record.last_seen_at = now
            if expired and record.verification_status != 'EXPIRED':
                _set_linked_scholarship_state(record, 'EXPIRED')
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
            else:
                record.save(update_fields=[
                    'collection_run',
                    'last_seen_at',
                    'updated_at',
                ])
            return 'unchanged', duplicate

        expired = bool(
            observation['deadline']
            and observation['deadline'] < date.today()
        )
        status = (
            'EXPIRED'
            if expired
            else _choice_value(
                observation['payload'].get('application_status'),
                Scholarship.STATUS_CHOICES,
                'UNKNOWN',
            )
        )
        _set_linked_scholarship_state(record, status)
        record.collection_run = run
        record.official_source_url = observation['official_url']
        record.official_application_url = observation['application_url']
        record.source_title = observation['title']
        record.normalized_title = observation['normalized_title']
        record.normalized_organization = observation['normalized_organization']
        record.normalized_deadline = observation['deadline']
        record.source_payload = observation['payload']
        record.content_hash = observation['content_hash']
        record.identity_fingerprint = observation['identity_fingerprint']
        record.similarity_fingerprint = observation['similarity_fingerprint']
        record.last_seen_at = now
        record.last_changed_at = now
        record.verification_status = 'EXPIRED' if expired else 'NEEDS_REVIEW'
        record.verified_at = None
        record.verified_by = None
        _set_record_scholarship(source, record, observation, duplicate)
        record.save()
        return 'updated', duplicate


def collect_scholarship_source(
    source,
    *,
    trigger_type='MANUAL',
    allow_inactive=False,
):
    """Collect one explicitly configured source without publishing records."""
    run = start_collection_run(
        source,
        trigger_type=trigger_type,
        collector_version=COLLECTOR_VERSION,
    )
    if run.status == 'CANCELLED':
        return run

    errors = {}
    config = source.collection_config or {}

    try:
        if not source.is_active and not (
            allow_inactive and trigger_type == 'MANUAL'
        ):
            raise CollectionError('source_inactive')
        if config.get('target') != 'scholarship':
            raise CollectionError('source_not_configured_for_scholarships')
        if source.collection_method not in (
            'RSS',
            'API',
            'STRUCTURED_DATA',
            'PERMITTED_HTML',
        ):
            raise CollectionError('collection_method_not_supported')
        mapped_fields = set(OPTIONAL_FIELD_MAP)
        mapped_fields.update({
            'items_path',
            'feed_url',
            'id_field',
            'title_field',
            'source_url_field',
            'description_field',
            'deadline_field',
            'application_url_field',
            'html_title_contains',
            'html_closed_phrase',
            'html_open_phrase',
            'application_link_contains',
            'official_application_url',
            'program_url_field',
            'programme_categories_field',
            'record_mode',
        })
        if any(
            key in config
            and not isinstance(config[key], str)
            for key in mapped_fields
        ):
            raise CollectionError('invalid_source_configuration')
        if (
            'facts' in config
            and (
                not isinstance(config['facts'], dict)
                or len(config['facts']) > len(OPTIONAL_FIELD_MAP)
                or any(
                    key not in OPTIONAL_FIELD_MAP.values()
                    for key in config['facts']
                )
            )
        ):
            raise CollectionError('invalid_source_configuration')
        if config.get('record_mode', 'SCHOLARSHIP') not in (
            'SCHOLARSHIP',
            'PROGRAM_REFERENCE',
        ):
            raise CollectionError('invalid_source_configuration')
        if (
            'application_link_hosts' in config
            and (
                not isinstance(config['application_link_hosts'], list)
                or any(
                    not isinstance(host, str)
                    or not host
                    or host != host.strip()
                    or '/' in host
                    or ':' in host
                    for host in config['application_link_hosts']
                )
            )
        ):
            raise CollectionError('invalid_source_configuration')
        section_fields = config.get('html_section_fields', {})
        if (
            not isinstance(section_fields, dict)
            or any(
                key not in OPTIONAL_FIELD_MAP.values()
                or not isinstance(headings, list)
                or not headings
                or any(not isinstance(heading, str) for heading in headings)
                for key, headings in section_fields.items()
            )
        ):
            raise CollectionError('invalid_source_configuration')
        if (
            config.get('official_application_url')
            and urlsplit(config['official_application_url']).scheme.lower() != 'https'
        ):
            raise CollectionError('unsafe_source_url')

        feed_url = config.get('feed_url') or source.base_url
        if not _robots_allowed(source, feed_url):
            raise CollectionError('robots_disallowed')
        content = _fetch_https(feed_url)
        if source.collection_method == 'RSS':
            items = _parse_rss(content)
        elif source.collection_method == 'PERMITTED_HTML':
            items = _parse_html_page(content, source, config)
        else:
            items = _parse_json_feed(content, config)

        for item in items:
            run.records_seen += 1
            try:
                observation = _map_feed_item(item, source, config)
                action, duplicate = _store_observation(
                    source,
                    run,
                    observation,
                    timezone.now(),
                )
            except (ValueError, ValidationError) as error:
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
