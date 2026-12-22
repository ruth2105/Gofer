import json
from datetime import date, timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.opportunities.models import (
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.opportunities.services.scholarship_collector import (
    CollectionError,
    collect_scholarship_source,
)
from apps.opportunities.services.opportunity_collector import (
    collect_opportunity_source,
)
from apps.scholarships.models import Scholarship
from apps.scholarships.services.matching import evaluate_scholarship
from apps.students.models import StudentProfile


class ScholarshipFeedCollectorTests(TestCase):
    def create_source(self, suffix, **overrides):
        source_data = {
            'name': f'Official feed {suffix}',
            'organization': 'Example University',
            'base_url': f'https://{suffix}.example.org/feed.xml',
            'source_type': 'UNIVERSITY',
            'collection_method': 'RSS',
            'is_active': True,
            'collection_config': {'target': 'scholarship'},
        }
        source_data.update(overrides)
        return OpportunitySource.objects.create(**source_data)

    def test_official_source_registry_is_opt_in_and_activation_requires_success(self):
        output = StringIO()
        call_command(
            'register_official_scholarship_sources',
            stdout=output,
        )
        self.assertEqual(OpportunitySource.objects.count(), 0)

        call_command(
            'register_official_scholarship_sources',
            apply=True,
            stdout=StringIO(),
        )
        self.assertEqual(OpportunitySource.objects.count(), 5)
        self.assertFalse(
            OpportunitySource.objects.filter(is_active=True).exists()
        )
        with self.assertRaises(CommandError):
            call_command(
                'register_official_scholarship_sources',
                apply=True,
                activate=True,
                stdout=StringIO(),
            )
        self.assertFalse(
            OpportunitySource.objects.filter(is_active=True).exists()
        )

    def test_registration_reuses_existing_trailing_slash_source(self):
        source = OpportunitySource.objects.create(
            name='Existing Chevening source',
            organization='Chevening',
            base_url='https://www.chevening.org/scholarships',
            source_type='GOVERNMENT',
            collection_method='PERMITTED_HTML',
            collection_config={'target': 'scholarship'},
            is_active=False,
        )

        output = StringIO()
        call_command(
            'register_official_scholarship_sources',
            apply=True,
            stdout=output,
        )

        self.assertEqual(
            OpportunitySource.objects.filter(
                base_url='https://www.chevening.org/scholarships'
            ).count(),
            1,
        )
        self.assertEqual(
            OpportunitySource.objects.get(pk=source.pk).name,
            'Existing Chevening source',
        )
        self.assertIn('existing; active=False', output.getvalue())

    @patch(
        'apps.opportunities.management.commands.collect_scholarship_sources.'
        'collect_scholarship_source'
    )
    def test_due_only_collection_skips_sources_within_interval(self, collect):
        due_source = self.create_source('due')
        recent_source = self.create_source('recent')
        recent_source.last_success_at = timezone.now()
        recent_source.save(update_fields=['last_success_at', 'updated_at'])
        collect.return_value = SimpleNamespace(
            status='SUCCEEDED',
            records_seen=1,
            records_created=1,
            records_updated=0,
            records_unchanged=0,
            records_flagged_duplicate=0,
            records_rejected=0,
        )

        call_command(
            'collect_scholarship_sources',
            due_only=True,
            stdout=StringIO(),
        )

        collect.assert_called_once_with(
            due_source,
            trigger_type='SCHEDULED',
            allow_inactive=False,
        )

    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Official Fellowship</title>'
            b'<link>https://jobs.example.org/fellowship/1</link>'
            b'<description>Official fellowship listing</description>'
            b'<application_deadline>2030-06-30</application_deadline>'
            b'</item></channel></rss>'
        ),
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    def test_general_rss_records_are_staged_unpublished(self, _robots, _fetch):
        source = OpportunitySource.objects.create(
            name='Official fellowship feed',
            organization='Example Foundation',
            base_url='https://jobs.example.org/feed.xml',
            source_type='ORGANIZATION',
            collection_method='RSS',
            is_active=True,
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
                'country': 'Ethiopia',
            },
        )

        run = collect_opportunity_source(source)

        self.assertEqual(run.status, 'SUCCEEDED')
        opportunity = Opportunity.objects.get(title='Official Fellowship')
        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertFalse(opportunity.is_published)
        self.assertEqual(opportunity.category, 'FELLOWSHIP')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(record.opportunity, opportunity)

    @staticmethod
    def rss_feed(title='Example award', deadline='2030-04-30'):
        return (
            '<rss><channel><item>'
            f'<title>{title}</title>'
            '<guid>award-1</guid>'
            '<link>https://university.example.org/scholarships/award-1</link>'
            '<application_url>https://apply.example.org/award-1</application_url>'
            f'<application_deadline>{deadline}</application_deadline>'
            '<description>Official scholarship announcement</description>'
            '</item></channel></rss>'
        ).encode()

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<rss><channel><item><title>Example award</title>'
                b'<guid>award-1</guid>'
                b'<link>https://university.example.org/scholarships/award-1</link>'
                b'<application_url>https://apply.example.org/award-1</application_url>'
                b'<application_deadline>2030-04-30</application_deadline>'
                b'<description>Official scholarship announcement</description>'
                b'</item></channel></rss>'
            ),
        ],
    )
    def test_rss_records_are_staged_unverified_and_unpublished(self, _fetch):
        source = self.create_source('university')

        run = collect_scholarship_source(source)

        self.assertEqual(run.status, 'SUCCEEDED')
        self.assertEqual(run.records_created, 1)
        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertEqual(record.source_title, 'Example award')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(
            record.normalized_deadline.isoformat(),
            '2030-04-30',
        )
        self.assertEqual(record.scholarship.name, 'Example award')
        self.assertFalse(record.scholarship.is_published)
        self.assertIsNone(record.scholarship.amount)
        self.assertEqual(
            record.scholarship.application_deadline.isoformat(),
            '2030-04-30',
        )
        self.assertEqual(_fetch.call_count, 2)

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<html><head><title>Official Award</title>'
                b'<meta name="description" content="Official program facts">'
                b'</head><body><h1>Official Award</h1></body></html>'
            ),
        ],
    )
    def test_permitted_html_source_creates_unpublished_draft(self, _fetch):
        source = self.create_source(
            'html',
            collection_method='PERMITTED_HTML',
            base_url='https://html.example.org/scholarship',
            collection_config={
                'target': 'scholarship',
                'html_title_contains': 'Official Award',
                'facts': {
                    'provider': 'Official Award Provider',
                    'destination': 'Japan',
                    'degree_level': 'POSTGRADUATE',
                },
            },
        )

        run = collect_scholarship_source(source)

        self.assertEqual(run.status, 'SUCCEEDED')
        record = OpportunitySourceRecord.objects.get(source=source)
        draft = Scholarship.objects.get(pk=record.scholarship_id)
        self.assertEqual(draft.name, 'Official Award')
        self.assertEqual(draft.description, 'Official program facts')
        self.assertEqual(draft.provider, 'Official Award Provider')
        self.assertEqual(draft.country, 'Japan')
        self.assertEqual(draft.level, 'POSTGRADUATE')
        self.assertIsNone(draft.application_deadline)
        self.assertEqual(draft.status, 'UNKNOWN')
        self.assertFalse(draft.is_published)
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(
            record.official_source_url,
            'https://html.example.org/scholarship',
        )
        self.assertEqual(_fetch.call_count, 2)

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<html><head><title>Canada-China Scholars Exchange</title>'
                b'</head><body><h1>Canada-China Scholars Exchange Program'
                b'</h1><p>Call for applications for the 2027-2028 academic '
                b'year is now open. The deadline to submit an application is '
                b'11:59 p.m. EST on January 12, 2027.</p>'
                b'<h2>Eligibility</h2><ul><li>Canadian citizenship.</li>'
                b'</ul></body></html>'
            ),
        ],
    )
    def test_html_open_phrase_extracts_deadline_and_eligibility(
        self,
        _fetch,
    ):
        source = self.create_source(
            'canada-china',
            organization=(
                'Global Affairs Canada and China Ministry of Education'
            ),
            base_url=(
                'https://www.educanada.ca/scholarships-bourses/can/'
                'ccsep-peucc.aspx?lang=eng'
            ),
            source_type='GOVERNMENT',
            collection_method='PERMITTED_HTML',
            is_active=False,
            collection_config={
                'target': 'scholarship',
                'record_mode': 'SCHOLARSHIP',
                'html_title_contains': 'Canada-China Scholars Exchange',
                'html_open_phrase': (
                    'Call for applications for the 2027-2028 academic year '
                    'is now open'
                ),
                'html_section_fields': {
                    'eligibility': ['Eligibility'],
                },
                'eligibility_field': 'eligibility',
                'facts': {
                    'provider': (
                        'Global Affairs Canada and the Ministry of Education '
                        'of the People’s Republic of China'
                    ),
                    'destination': 'China',
                    'eligible_nationalities': ['CA'],
                    'provider_type': 'GOVERNMENT',
                    'program_type': 'GENERAL',
                },
            },
        )

        run = collect_scholarship_source(source, allow_inactive=True)

        record = OpportunitySourceRecord.objects.get(source=source)
        scholarship = record.scholarship
        self.assertEqual(run.status, 'SUCCEEDED')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(record.normalized_deadline, date(2027, 1, 12))
        self.assertEqual(scholarship.application_deadline, date(2027, 1, 12))
        self.assertEqual(scholarship.status, 'OPEN')
        self.assertEqual(scholarship.country, 'China')
        self.assertEqual(scholarship.target_countries, ['CA'])
        self.assertIn('Canadian citizenship.', scholarship.eligibility)
        self.assertEqual(scholarship.application_url, '')
        self.assertFalse(scholarship.is_published)
        self.assertFalse(source.is_active)

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<rss xmlns:atom="http://www.w3.org/2005/Atom"><channel><item>'
                b'<title>Erasmus Master in Data Science</title>'
                b'<atom:id>https://www.eacea.ec.europa.eu/node/372</atom:id>'
                b'<guid>https://program.example.org/</guid>'
                b'<link>https://program.example.org/</link>'
                b'<description>Official catalogue project record</description>'
                b'<category domain="Studies">Data science</category>'
                b'<category domain="ECTS Duration">24 months</category>'
                b'<pubDate>Fri, 27 Nov 2026 14:49:33 +0100</pubDate>'
                b'</item><item>'
                b'<title>Erasmus Master in Climate Change</title>'
                b'<atom:id>https://www.eacea.ec.europa.eu/node/373</atom:id>'
                b'<guid>https://climate.example.org/</guid>'
                b'<link>https://climate.example.org/</link>'
                b'<description>Second official catalogue project</description>'
                b'<category domain="Studies">Environmental studies</category>'
                b'</item></channel></rss>'
            ),
        ],
    )
    def test_catalogue_rss_stores_program_references_without_award_drafts(
        self,
        _fetch,
    ):
        source = self.create_source(
            'erasmus-catalogue',
            collection_config={
                'target': 'scholarship',
                'record_mode': 'PROGRAM_REFERENCE',
                'source_url_field': 'id',
                'id_field': 'id',
                'program_url_field': 'link',
                'programme_categories_field': 'category',
            },
        )

        run = collect_scholarship_source(source)

        record = OpportunitySourceRecord.objects.get(
            source=source,
            source_title='Erasmus Master in Data Science',
        )
        self.assertEqual(run.records_created, 2)
        self.assertEqual(record.record_kind, 'PROGRAM_REFERENCE')
        self.assertEqual(
            record.official_source_url,
            'https://www.eacea.ec.europa.eu/node/372',
        )
        self.assertEqual(
            record.source_payload['program_url'],
            'https://program.example.org/',
        )
        self.assertEqual(record.official_application_url, '')
        self.assertEqual(
            record.source_payload['catalogue_categories'],
            [
                {'domain': 'Studies', 'value': 'Data science'},
                {'domain': 'ECTS Duration', 'value': '24 months'},
            ],
        )
        self.assertIsNone(record.scholarship_id)
        self.assertEqual(
            OpportunitySourceRecord.objects.filter(source=source).count(),
            2,
        )
        self.assertEqual(Scholarship.objects.count(), 0)
        verifier = User.objects.create_user(
            email='verified-reference@example.org',
            password='SecurePassword123!',
            role='ADMIN',
        )
        record.verification_status = 'VERIFIED'
        record.verified_at = timezone.now()
        record.verified_by = verifier
        record.save()
        self.assertEqual(record.verification_status, 'VERIFIED')

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<html><head><title>Commonwealth Master&#8217;s Scholarships'
                b'</title><meta name="description" '
                b'content="A Commonwealth Master&#8217;s award."></head><body>'
                b'<h1>Commonwealth Master&#8217;s Scholarships</h1>'
                b'<h2>How to apply</h2><p>Applications for Commonwealth '
                b'Master&#8217;s Scholarships for the 2027/28 academic year '
                b'are now closed. Closing date: Tuesday 20 October.</p>'
                b'<a href="https://portal.csccentralonline.org.uk/application">'
                b'CSC Central</a>'
                b'<h2>Applicant eligibility</h2><ul>'
                b'<li>Be a citizen of an eligible Commonwealth country.</li>'
                b'<li>Be permanently resident in an eligible country.</li>'
                b'</ul><h2>Eligible countries</h2><ul><li>Ghana</li></ul>'
                b'<h2>Supporting documentation</h2><ul>'
                b'<li>Proof of citizenship.</li><li>Academic transcripts.</li>'
                b'</ul><h2>Financial assistance</h2><ul>'
                b'<li>Full approved tuition fees.</li>'
                b'<li>Approved return airfare.</li>'
                b'<li>Monthly stipend at the current official rate.</li>'
                b'</ul></body></html>'
            ),
        ],
    )
    def test_commonwealth_award_extracts_confirmed_facts_but_not_partial_date(
        self,
        _fetch,
    ):
        source = self.create_source(
            'commonwealth',
            collection_method='PERMITTED_HTML',
            base_url='https://cscuk.fcdo.gov.uk/scholarships/masters/',
            collection_config={
                'target': 'scholarship',
                'record_mode': 'SCHOLARSHIP',
                'html_title_contains': 'Commonwealth Master',
                'html_closed_phrase': (
                    'applications for commonwealth master’s scholarships for '
                    'the 2027/28 academic year are now closed'
                ),
                'application_link_contains': 'CSC Central',
                'application_link_hosts': [
                    'portal.csccentralonline.org.uk',
                ],
                'html_section_fields': {
                    'eligibility': [
                        'Applicant eligibility',
                        'Eligible countries',
                    ],
                    'required_documents': ['Supporting documentation'],
                    'benefits': ['Financial assistance'],
                },
                'eligibility_field': 'eligibility',
                'required_documents_field': 'required_documents',
                'benefits_field': 'benefits',
                'facts': {
                    'provider': 'Commonwealth Scholarship Commission in the UK',
                    'destination': 'United Kingdom',
                    'degree_level': 'POSTGRADUATE',
                    'scholarship_type': 'FULL',
                    'funding_type': 'FULLY_FUNDED',
                    'provider_type': 'GOVERNMENT',
                    'tuition_coverage_percent': 100,
                    'travel_support': True,
                    'application_fee': 0,
                },
            },
        )

        run = collect_scholarship_source(source)
        record = OpportunitySourceRecord.objects.get(source=source)
        draft = record.scholarship

        self.assertEqual(run.status, 'SUCCEEDED')
        self.assertEqual(record.record_kind, 'SCHOLARSHIP')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(
            record.official_application_url,
            'https://portal.csccentralonline.org.uk/application',
        )
        self.assertIsNotNone(record.source_payload['source_page_content_hash'])
        self.assertEqual(record.normalized_deadline, None)
        self.assertEqual(draft.application_deadline, None)
        self.assertEqual(draft.status, 'CLOSED')
        self.assertEqual(draft.funding_type, 'FULLY_FUNDED')
        self.assertEqual(draft.tuition_coverage_percent, 100)
        self.assertEqual(draft.travel_support, True)
        self.assertIsNone(draft.monthly_stipend_amount)
        self.assertIn('Ghana', ' '.join(draft.eligibility))
        self.assertIn('Academic transcripts.', draft.documents_required)
        self.assertEqual(draft.benefits[1], 'Approved return airfare.')
        self.assertFalse(draft.is_published)

        profile_user = User.objects.create_user(
            email='draft-matcher@example.org',
            password='SecurePassword123!',
            role='STUDENT',
        )
        profile, _ = StudentProfile.objects.get_or_create(user=profile_user)
        match = evaluate_scholarship(profile, draft)
        self.assertEqual(match['status'], 'NEEDS_VERIFICATION')
        self.assertIn('nationality_eligibility', match['needs_verification'])
        self.assertEqual(
            APIClient().get(
                '/api/v1/scholarships/',
                {'level': 'POSTGRADUATE'},
            ).data['count'],
            0,
        )

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<html><head><title>Closed Award</title></head>'
                b'<body><h1>Closed Award</h1>'
                b'<p>Applications are now closed for this award.</p>'
                b'</body></html>'
            ),
        ],
    )
    def test_explicit_closed_phrase_is_extracted(self, _fetch):
        source = self.create_source(
            'closed-html',
            collection_method='PERMITTED_HTML',
            base_url='https://closed.example.org/scholarship',
            collection_config={
                'target': 'scholarship',
                'html_title_contains': 'Closed Award',
                'html_closed_phrase': 'applications are now closed',
            },
        )

        collect_scholarship_source(source)

        draft = Scholarship.objects.get(
            source_records__source=source,
        )
        self.assertEqual(draft.status, 'CLOSED')
        self.assertFalse(draft.is_published)

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            (
                b'<rss><channel><item><title>Past award</title>'
                b'<guid>past-award</guid>'
                b'<link>https://university.example.org/past-award</link>'
                b'<application_deadline>'
                + (date.today() - timedelta(days=1)).isoformat().encode()
                + b'</application_deadline></item></channel></rss>'
            ),
        ],
    )
    def test_expired_records_are_marked_expired_and_unpublished(self, _fetch):
        source = self.create_source('expired')

        run = collect_scholarship_source(source)

        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertEqual(run.records_created, 1)
        self.assertEqual(record.verification_status, 'EXPIRED')
        self.assertEqual(record.scholarship.status, 'EXPIRED')
        self.assertFalse(record.scholarship.is_published)

    @patch('apps.opportunities.services.scholarship_collector._fetch_https')
    def test_changed_feed_item_requires_review(self, fetch):
        first = self.create_source('first')
        second = self.create_source('second')

        fetch.side_effect = [b'', self.rss_feed()]
        collect_scholarship_source(first)
        first_record = OpportunitySourceRecord.objects.get(source=first)
        first_record.scholarship.status = 'OPEN'
        first_record.scholarship.save(update_fields=['status', 'updated_at'])

        fetch.side_effect = [b'', self.rss_feed('Example award revised')]
        second_run = collect_scholarship_source(second)
        second_record = OpportunitySourceRecord.objects.get(source=second)
        self.assertEqual(second_run.records_flagged_duplicate, 0)

        fetch.side_effect = [b'', self.rss_feed('Example award revised')]
        update_run = collect_scholarship_source(first)
        first_record.refresh_from_db()
        self.assertEqual(update_run.records_updated, 1)
        self.assertEqual(first_record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(first_record.source_title, 'Example award revised')
        first_record.scholarship.refresh_from_db()
        self.assertEqual(first_record.scholarship.status, 'UNKNOWN')
        self.assertEqual(second_record.verification_status, 'NEEDS_REVIEW')

    @patch('apps.opportunities.services.scholarship_collector._fetch_https')
    def test_same_identity_from_another_source_is_flagged_without_publishing(self, fetch):
        first = self.create_source('one')
        second = self.create_source('two')
        fetch.side_effect = [
            b'',
            self.rss_feed(),
            b'',
            self.rss_feed(),
        ]

        collect_scholarship_source(first)
        duplicate_run = collect_scholarship_source(second)

        record = OpportunitySourceRecord.objects.get(source=second)
        self.assertEqual(duplicate_run.records_flagged_duplicate, 1)
        self.assertTrue(record.source_payload['possible_duplicate'])
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertIsNone(record.scholarship_id)
        self.assertEqual(Scholarship.objects.count(), 1)

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        return_value=b'User-agent: *\nDisallow: /',
    )
    def test_robots_disallow_prevents_feed_fetch(self, fetch):
        source = self.create_source('blocked')

        run = collect_scholarship_source(source)

        self.assertEqual(run.status, 'FAILED')
        self.assertEqual(run.error_summary['error_code'], 'robots_disallowed')
        self.assertEqual(run.records_seen, 0)
        self.assertEqual(fetch.call_count, 1)

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[b'', json.dumps({
            'data': [{
                'id': 'award-json-1',
                'title': 'JSON scholarship',
                'page': 'https://provider.example.org/award',
                'apply': 'https://apply.example.org/award',
            }],
        }).encode()],
    )
    def test_json_source_uses_explicit_field_mapping(self, _fetch):
        source = self.create_source(
            'json',
            base_url='https://json.example.org/feed',
            collection_method='API',
            collection_config={
                'target': 'scholarship',
                'items_path': 'data',
                'id_field': 'id',
                'title_field': 'title',
                'source_url_field': 'page',
                'application_url_field': 'apply',
            },
        )

        run = collect_scholarship_source(source)

        self.assertEqual(run.records_created, 1)
        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertEqual(record.source_title, 'JSON scholarship')
        self.assertEqual(
            record.official_application_url,
            'https://apply.example.org/award',
        )

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[
            b'',
            b'<rss><channel><item><title>Invalid URL award</title>'
            b'<guid>invalid-url</guid>'
            b'<link>http://provider.example.org/award</link>'
            b'</item></channel></rss>',
        ],
    )
    def test_invalid_source_record_is_rejected_and_run_is_partial(self, _fetch):
        source = self.create_source('invalid')

        run = collect_scholarship_source(source)

        self.assertEqual(run.status, 'PARTIAL')
        self.assertEqual(run.records_seen, 1)
        self.assertEqual(run.records_rejected, 1)
        self.assertEqual(run.error_summary['invalid_source_record'], 1)
        self.assertFalse(OpportunitySourceRecord.objects.filter(source=source).exists())
        self.assertFalse(Scholarship.objects.exists())

    @patch(
        'apps.opportunities.services.scholarship_collector._fetch_https',
        side_effect=[b'', CollectionError('source_http_error')],
    )
    def test_failed_source_request_records_failure_without_creating_data(
        self,
        _fetch,
    ):
        source = self.create_source('request-failure')

        run = collect_scholarship_source(source)

        source.refresh_from_db()
        self.assertEqual(run.status, 'FAILED')
        self.assertEqual(run.error_summary, {'error_code': 'source_http_error'})
        self.assertEqual(source.last_error_code, 'source_http_error')
        self.assertIsNotNone(source.last_failure_at)
        self.assertEqual(OpportunitySourceRecord.objects.count(), 0)
        self.assertEqual(Scholarship.objects.count(), 0)

    @patch('apps.opportunities.services.scholarship_collector._fetch_https')
    def test_unchanged_source_refreshes_last_seen_without_content_change(
        self,
        fetch,
    ):
        source = self.create_source('unchanged')
        fetch.side_effect = [
            b'',
            self.rss_feed(),
            b'',
            self.rss_feed(),
        ]

        collect_scholarship_source(source)
        record = OpportunitySourceRecord.objects.get(source=source)
        initial_last_seen = record.last_seen_at
        initial_last_changed = record.last_changed_at

        run = collect_scholarship_source(source)

        record.refresh_from_db()
        self.assertEqual(run.records_unchanged, 1)
        self.assertGreaterEqual(record.last_seen_at, initial_last_seen)
        self.assertEqual(record.last_changed_at, initial_last_changed)

