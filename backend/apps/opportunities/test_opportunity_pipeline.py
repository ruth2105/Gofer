from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.opportunities.models import (
    CollectionRun,
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.opportunities.services.opportunity_collector import (
    collect_opportunity_source,
)
from apps.opportunities.services.collection_runs import start_collection_run
from apps.scholarships.models import Scholarship


class OpportunityCollectorPipelineTests(TestCase):
    def create_source(self, name='Official opportunity feed', **overrides):
        source_data = {
            'name': name,
            'organization': 'European Commission EURAXESS',
            'base_url': 'https://euraxess.ec.europa.eu/jobs/search',
            'source_type': 'GOVERNMENT',
            'collection_method': 'PERMITTED_HTML',
            'is_active': True,
            'collection_config': {
                'target': 'opportunity',
                'adapter': 'euraxess_jobs',
                'category': 'JOB',
                'max_records': 5,
            },
        }
        source_data.update(overrides)
        return OpportunitySource.objects.create(**source_data)

    def test_collection_for_source_with_active_run_is_skipped(self):
        source = self.create_source()
        active_run = CollectionRun.objects.create(source=source)

        run = collect_opportunity_source(source)

        self.assertEqual(run.status, 'CANCELLED')
        self.assertEqual(
            run.error_summary['error_code'],
            'source_collection_already_running',
        )
        active_run.refresh_from_db()
        self.assertEqual(active_run.status, 'RUNNING')

    def test_stale_collection_run_is_marked_failed_before_new_run_starts(self):
        source = self.create_source()
        stale_run = CollectionRun.objects.create(
            source=source,
            started_at=timezone.now() - timedelta(minutes=31),
        )

        run = start_collection_run(
            source,
            trigger_type='SCHEDULED',
            collector_version='test',
        )

        stale_run.refresh_from_db()
        self.assertEqual(stale_run.status, 'FAILED')
        self.assertEqual(
            stale_run.error_summary['error_code'],
            'stale_run_recovered',
        )
        self.assertEqual(run.status, 'RUNNING')

    @staticmethod
    def listing_html():
        return (
            b'<html><body>'
            b'<span class="ecl-label ecl-label--low">JOB</span>'
            b'<span class="ecl-label ecl-label--highlight">Sweden</span>'
            b'<article class="ecl-content-item">'
            b'<ul class="ecl-content-block__primary-meta-container">'
            b'<li><a href="/partnering/example">Example Research Institute</a></li>'
            b'</ul>'
            b'<h3 class="ecl-content-block__title">'
            b'<a href="/jobs/123456"><span>Research Associate</span></a></h3>'
            b'<div class="ecl-content-block__description">'
            b'<p>Research role in marine biotechnology.</p></div>'
            b'<div class="id-Work-Locations">'
            b'Work Locations: Number of offers: 1, Sweden, Stockholm</div>'
            b'<div class="id-Application-Deadline">'
            b'<time datetime="2031-02-20">20 Feb 2031</time></div>'
            b'</article></body></html>'
        )

    @staticmethod
    def detail_html(deadline='2031-02-20'):
        return (
            '<html><body>'
            '<h1>Job offer</h1>'
            '<h2 id="offer-description">Offer description</h2>'
            '<p>Research role in marine biotechnology.</p>'
            '<dl>'
            '<dt>Organisation/Company</dt><dd>Example Research Institute</dd>'
            '<dt>Country</dt><dd>Sweden</dd>'
            '<dt>Job Status</dt><dd>Full-time</dd>'
            f'<dt>Application Deadline</dt><dd><time datetime="{deadline}">'
            f'{deadline}</time></dd>'
            '</dl>'
            '<h2 id="where-to-apply">Where to apply</h2>'
            '<a href="https://careers.example.eu/apply/123456">Apply here</a>'
            '</body></html>'
        ).encode()

    @patch(
        'apps.opportunities.services.opportunity_collector._load_robots_parser',
        return_value=None,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        side_effect=[
            listing_html.__func__(),
            detail_html.__func__(),
            listing_html.__func__(),
            detail_html.__func__(),
        ],
    )
    def test_euraxess_detail_is_staged_and_repeat_collection_is_idempotent(
        self,
        _fetch,
        _robots,
        _robots_parser,
    ):
        source = self.create_source()

        first_run = collect_opportunity_source(source)
        second_run = collect_opportunity_source(source)

        opportunity = Opportunity.objects.get(title='Research Associate')
        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertEqual(first_run.records_created, 1)
        self.assertEqual(second_run.records_unchanged, 1)
        self.assertEqual(Opportunity.objects.count(), 1)
        self.assertEqual(opportunity.category, 'JOB')
        self.assertEqual(opportunity.organization, 'Example Research Institute')
        self.assertEqual(opportunity.country, 'Sweden')
        self.assertEqual(opportunity.application_deadline, date(2031, 2, 20))
        self.assertEqual(
            opportunity.application_url,
            'https://careers.example.eu/apply/123456',
        )
        self.assertEqual(record.record_kind, 'OPPORTUNITY')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertFalse(opportunity.is_published)

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Research Fellowship</title>'
            b'<guid>fellowship-123</guid>'
            b'<link>https://funding.example.eu/fellowship-123</link>'
            b'<description>Research funding for early-career researchers.</description>'
            b'<application_deadline>2020-01-01</application_deadline>'
            b'</item></channel></rss>'
        ),
    )
    def test_past_deadlines_are_staged_as_expired(self, _fetch, _robots):
        source = self.create_source(
            name='Official fellowship feed',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )

        run = collect_opportunity_source(source)

        opportunity = Opportunity.objects.get(title='Research Fellowship')
        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertEqual(run.status, 'SUCCEEDED')
        self.assertEqual(opportunity.status, 'EXPIRED')
        self.assertEqual(record.verification_status, 'EXPIRED')
        self.assertFalse(opportunity.is_published)

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Research Fellowship</title>'
            b'<guid>fellowship-123</guid>'
            b'<link>https://funding.example.eu/fellowship-123</link>'
            b'<description>Research funding for early-career researchers.</description>'
            b'<application_deadline>2031-01-01</application_deadline>'
            b'</item></channel></rss>'
        ),
    )
    def test_duplicate_source_records_link_to_one_opportunity(self, _fetch, _robots):
        first_source = self.create_source(
            name='Official fellowship feed one',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed-one.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )
        second_source = self.create_source(
            name='Official fellowship feed two',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed-two.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )

        first_run = collect_opportunity_source(first_source)
        second_run = collect_opportunity_source(second_source)

        self.assertEqual(first_run.records_created, 1)
        self.assertEqual(second_run.records_created, 1)
        self.assertEqual(second_run.records_flagged_duplicate, 1)
        self.assertEqual(Opportunity.objects.count(), 1)
        self.assertEqual(OpportunitySourceRecord.objects.count(), 2)

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel>'
            b'<item><title>Research Fellowship</title><guid>listing-1</guid>'
            b'<link>https://funding.example.eu/listing-1</link>'
            b'<application_deadline>2031-01-01</application_deadline></item>'
            b'<item><title>Research Fellowship</title><guid>listing-2</guid>'
            b'<link>https://funding.example.eu/listing-2</link>'
            b'<application_deadline>2031-01-01</application_deadline></item>'
            b'</channel></rss>'
        ),
    )
    def test_duplicates_within_one_feed_are_flagged_and_deduplicated(
        self,
        _fetch,
        _robots,
    ):
        source = self.create_source(
            name='Official fellowship feed',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )

        run = collect_opportunity_source(source)

        self.assertEqual(run.records_seen, 2)
        self.assertEqual(run.records_created, 2)
        self.assertEqual(run.records_flagged_duplicate, 1)
        self.assertEqual(Opportunity.objects.count(), 1)
        self.assertEqual(OpportunitySourceRecord.objects.count(), 2)

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        side_effect=[
            (
                b'<rss><channel><item><title>Published Fellowship</title>'
                b'<guid>published-1</guid>'
                b'<link>https://funding.example.eu/fellowship-1</link>'
                b'<application_url>https://funding.example.eu/apply/1</application_url>'
                b'<application_deadline>2031-01-01</application_deadline>'
                b'</item></channel></rss>'
            ),
            (
                b'<rss><channel><item><title>Published Fellowship</title>'
                b'<guid>published-1</guid>'
                b'<link>https://funding.example.eu/fellowship-1</link>'
                b'<application_url>https://funding.example.eu/apply/1</application_url>'
                b'<application_deadline>2031-01-01</application_deadline>'
                b'</item></channel></rss>'
            ),
        ],
    )
    def test_new_duplicate_source_does_not_unpublish_existing_listing(
        self,
        _fetch,
        _robots,
    ):
        first_source = self.create_source(
            name='Official fellowship feed one',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed-one.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )
        second_source = self.create_source(
            name='Official fellowship feed two',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed-two.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )
        collect_opportunity_source(first_source)
        opportunity = Opportunity.objects.get(title='Published Fellowship')
        first_record = OpportunitySourceRecord.objects.get(source=first_source)
        admin = User.objects.create_user(
            email='published-reviewer@example.org',
            password='Strong-Test-Password-123!',
            role='SUPERADMIN',
            is_staff=True,
            is_superuser=True,
        )
        first_record.verification_status = 'VERIFIED'
        first_record.verified_at = timezone.now()
        first_record.verified_by = admin
        first_record.save()
        opportunity.is_published = True
        opportunity.save()

        run = collect_opportunity_source(second_source)

        opportunity.refresh_from_db()
        second_record = OpportunitySourceRecord.objects.get(source=second_source)
        self.assertEqual(run.records_flagged_duplicate, 1)
        self.assertTrue(opportunity.is_published)
        self.assertIsNone(second_record.opportunity_id)
        self.assertEqual(second_record.verification_status, 'NEEDS_REVIEW')

    def test_legacy_bulk_publish_command_cannot_verify_or_publish(self):
        user_count = User.objects.count()

        with self.assertRaises(CommandError):
            call_command(
                'publish_collected_opportunities',
                apply=True,
                stdout=StringIO(),
            )

        self.assertEqual(User.objects.count(), user_count)
        self.assertFalse(Opportunity.objects.filter(is_published=True).exists())
        self.assertFalse(
            OpportunitySourceRecord.objects.filter(
                verification_status='VERIFIED',
            ).exists()
        )

    def test_scholarship_bulk_publish_command_cannot_verify_or_publish(self):
        source = self.create_source(
            name='Official scholarship source',
            collection_config={'target': 'scholarship'},
            reliability_status='HEALTHY',
        )
        deadline = date.today() + timedelta(days=30)
        scholarship = Scholarship.objects.create(
            name='Reviewed Scholarship Draft',
            provider='Official Provider',
            status='OPEN',
            application_deadline=deadline,
            application_url='https://official.example.org/apply',
            website_url='https://official.example.org/',
        )
        run = CollectionRun.objects.create(source=source)
        record = OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            scholarship=scholarship,
            source_record_key='reviewed-scholarship',
            official_source_url='https://official.example.org/award',
            official_application_url=scholarship.application_url,
            source_title=scholarship.name,
            normalized_title=scholarship.name,
            normalized_organization=scholarship.provider,
            normalized_deadline=deadline,
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
            source_payload={'record_kind': 'SCHOLARSHIP'},
            verification_status='NEEDS_REVIEW',
        )
        user_count = User.objects.count()

        with self.assertRaises(CommandError):
            call_command(
                'publish_collected_scholarships',
                apply=True,
                stdout=StringIO(),
            )

        scholarship.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(User.objects.count(), user_count)
        self.assertFalse(scholarship.is_published)
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')

    def test_official_opportunity_source_registration_is_inactive_by_default(self):
        output = StringIO()

        call_command(
            'register_official_opportunity_sources',
            apply=True,
            stdout=output,
        )

        source = OpportunitySource.objects.get(
            base_url='https://euraxess.ec.europa.eu/jobs/search'
        )
        nsf_source = OpportunitySource.objects.get(
            base_url='https://www.nsf.gov/rss/rss_www_funding.xml'
        )
        self.assertFalse(source.is_active)
        self.assertEqual(source.collection_config['adapter'], 'euraxess_jobs')
        self.assertFalse(nsf_source.is_active)
        self.assertEqual(nsf_source.collection_method, 'RSS')
        self.assertEqual(nsf_source.collection_config['category'], 'GRANT')
        self.assertIn('EURAXESS', output.getvalue())
        self.assertIn('National Science Foundation', output.getvalue())

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Research Infrastructure Grant</title>'
            b'<guid>nsf-opportunity-123</guid>'
            b'<link>https://www.nsf.gov/funding/opportunities/example</link>'
            b'<description>Official NSF funding program description.</description>'
            b'</item></channel></rss>'
        ),
    )
    def test_nsf_rss_entries_stage_as_unpublished_grants(self, _fetch, _robots):
        source = self.create_source(
            name='U.S. National Science Foundation Funding Opportunities',
            organization='U.S. National Science Foundation',
            base_url='https://www.nsf.gov/rss/rss_www_funding.xml',
            source_type='GOVERNMENT',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'GRANT',
            },
        )

        run = collect_opportunity_source(source)

        opportunity = Opportunity.objects.get(
            title='Research Infrastructure Grant'
        )
        record = OpportunitySourceRecord.objects.get(source=source)
        self.assertEqual(run.status, 'SUCCEEDED')
        self.assertEqual(run.records_created, 1)
        self.assertEqual(opportunity.category, 'GRANT')
        self.assertIsNone(opportunity.application_deadline)
        self.assertFalse(opportunity.is_published)
        self.assertEqual(record.record_kind, 'OPPORTUNITY')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Verified Research Fellowship</title>'
            b'<guid>verified-fellowship-1</guid>'
            b'<link>https://funding.example.eu/fellowship-1</link>'
            b'<application_url>https://funding.example.eu/apply/1</application_url>'
            b'<application_deadline>2031-01-01</application_deadline>'
            b'<description>Verified fellowship listing.</description>'
            b'</item></channel></rss>'
        ),
    )
    def test_only_admin_verified_and_published_records_reach_public_api(
        self,
        _fetch,
        _robots,
    ):
        source = self.create_source(
            name='Official fellowship feed',
            organization='Example Foundation',
            base_url='https://funding.example.eu/feed.xml',
            collection_method='RSS',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )
        collect_opportunity_source(source)
        opportunity = Opportunity.objects.get(
            title='Verified Research Fellowship'
        )
        record = OpportunitySourceRecord.objects.get(source=source)
        client = APIClient()

        self.assertEqual(client.get('/api/v1/opportunities/').data['count'], 0)

        admin = User.objects.create_user(
            email='opportunity-reviewer@example.org',
            password='Strong-Test-Password-123!',
            role='SUPERADMIN',
            is_staff=True,
            is_superuser=True,
        )
        record.verification_status = 'VERIFIED'
        record.verified_at = timezone.now()
        record.verified_by = admin
        record.save()
        opportunity.is_published = True
        opportunity.save()

        response = client.get('/api/v1/opportunities/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['title'],
            'Verified Research Fellowship',
        )

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Inactive Feed Fellowship</title>'
            b'<guid>inactive-fellowship</guid>'
            b'<link>https://funding.example.eu/inactive-fellowship</link>'
            b'<description>Manual pre-activation source check.</description>'
            b'</item></channel></rss>'
        ),
    )
    def test_inactive_source_can_be_manually_tested_without_activating_it(
        self,
        _fetch,
        _robots,
    ):
        source = self.create_source(
            name='Inactive official fellowship feed',
            organization='Example Foundation',
            base_url='https://funding.example.eu/inactive.xml',
            collection_method='RSS',
            is_active=False,
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
        )

        run = collect_opportunity_source(source, allow_inactive=True)

        source.refresh_from_db()
        self.assertEqual(run.status, 'SUCCEEDED')
        self.assertFalse(source.is_active)
        self.assertEqual(source.reliability_status, 'HEALTHY')
        self.assertFalse(
            Opportunity.objects.get(
                title='Inactive Feed Fellowship'
            ).is_published
        )

    @patch(
        'apps.opportunities.services.opportunity_collector._load_robots_parser',
        return_value=None,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        side_effect=[True, False],
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=listing_html.__func__(),
    )
    def test_partial_detail_collection_degrades_source_health(
        self,
        _fetch,
        _robots,
        _robots_parser,
    ):
        source = self.create_source()

        run = collect_opportunity_source(source)

        source.refresh_from_db()
        self.assertEqual(run.status, 'PARTIAL')
        self.assertEqual(run.records_seen, 1)
        self.assertEqual(run.records_created, 1)
        self.assertEqual(run.records_rejected, 0)
        opportunity = Opportunity.objects.get(title='Research Associate')
        self.assertEqual(opportunity.organization, 'Example Research Institute')
        self.assertEqual(opportunity.country, 'Sweden')
        self.assertEqual(opportunity.application_deadline, date(2031, 2, 20))
        self.assertEqual(source.reliability_status, 'DEGRADED')
