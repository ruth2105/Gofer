
from datetime import date, timedelta
from io import StringIO
from types import SimpleNamespace

from django.contrib.admin.sites import AdminSite
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.common.models import Country
from apps.opportunities.models import (
    CollectionRun,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.students.models import StudentProfile
from .admin import ScholarshipAdmin, ScholarshipAdminForm
from .models import Scholarship
from .serializers import ScholarshipDetailSerializer


class ScholarshipPublicApiTests(APITestCase):
    """Tests for the public scholarship API."""

    def setUp(self):
        """Create Country records needed for nationality filtering tests."""
        Country.objects.create(
            code='ET',
            name='Ethiopia',
            is_active=True,
        )

    def create_scholarship(self, name, *, is_published, country='Ethiopia'):
        scholarship = Scholarship.objects.create(
            name=name,
            description=f'{name} description',
            short_description=f'{name} summary',
            provider='Gofer test provider',
            country=country,
            type='FULL',
            level='GRADUATE',
            amount=1000,
            amount_type='Full tuition',
            application_deadline=date.today() + timedelta(days=90),
            application_url='https://provider.example.org/apply/',
            website_url='https://provider.example.org/',
        )
        if is_published:
            self.add_verified_source(scholarship)
            scholarship.is_published = True
            scholarship.save()
        return scholarship

    def add_verified_source(self, scholarship):
        verifier = User.objects.create_user(
            email=f'verifier-{scholarship.pk}@example.org',
            password='SecurePassword123!',
            role='ADMIN',
        )
        source = OpportunitySource.objects.create(
            name=f'Official source {scholarship.slug}',
            organization=scholarship.provider,
            base_url=f'https://{scholarship.slug}.example.org/',
            source_type='UNIVERSITY',
            collection_method='API',
            is_active=True,
        )
        run = CollectionRun.objects.create(source=source)
        return OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            scholarship=scholarship,
            source_record_key=f'scholarship-{scholarship.pk}',
            official_source_url=f'https://{scholarship.slug}.example.org/award/',
            official_application_url=scholarship.application_url,
            source_title=scholarship.name,
            normalized_title=scholarship.name.lower(),
            normalized_organization=scholarship.provider.lower(),
            normalized_deadline=scholarship.application_deadline,
            source_payload={'title': scholarship.name},
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
            verification_status='VERIFIED',
            verified_at=timezone.now(),
            verified_by=verifier,
        )

    def test_public_list_includes_only_published_scholarships(self):
        published = self.create_scholarship(
            'Published award',
            is_published=True,
        )
        self.create_scholarship(
            'Unpublished draft',
            is_published=False,
        )

        response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['slug'], published.slug)
        self.assertIsNotNone(published.published_at)

    def test_unverified_scholarship_appears_only_after_admin_verification_and_publish(self):
        scholarship = self.create_scholarship(
            'Reviewed Erasmus Mundus award',
            is_published=False,
        )
        source = OpportunitySource.objects.create(
            name='Official scholarship source',
            organization=scholarship.provider,
            base_url='https://official-provider.example.org/',
            source_type='OFFICIAL_PROVIDER',
            collection_method='API',
            is_active=True,
        )
        run = CollectionRun.objects.create(source=source)
        source_record = OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            scholarship=scholarship,
            source_record_key='reviewed-erasmus-mundus-award',
            official_source_url='https://official-provider.example.org/award/',
            official_application_url=scholarship.application_url,
            source_title=scholarship.name,
            normalized_title=scholarship.name.lower(),
            normalized_organization=scholarship.provider.lower(),
            normalized_deadline=scholarship.application_deadline,
            source_payload={
                'title': scholarship.name,
                'record_kind': 'SCHOLARSHIP',
            },
            content_hash='c' * 64,
            identity_fingerprint='d' * 64,
            verification_status='NEEDS_REVIEW',
        )

        pending_response = self.client.get('/api/v1/scholarships/')
        self.assertEqual(pending_response.status_code, status.HTTP_200_OK)
        self.assertEqual(pending_response.data['count'], 0)

        verifier = User.objects.create_user(
            email='reviewer@example.org',
            password='SecurePassword123!',
            role='ADMIN',
        )
        source_record.verification_status = 'VERIFIED'
        source_record.verified_at = timezone.now()
        source_record.verified_by = verifier
        source_record.save()

        scholarship.is_published = True
        scholarship.save()

        published_response = self.client.get('/api/v1/scholarships/')
        self.assertEqual(published_response.status_code, status.HTTP_200_OK)
        self.assertEqual(published_response.data['count'], 1)
        self.assertEqual(
            published_response.data['results'][0]['slug'],
            scholarship.slug,
        )

    def test_empty_catalogue_returns_empty_paginated_response(self):
        response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertIsNone(response.data['next'])
        self.assertIsNone(response.data['previous'])
        self.assertEqual(response.data['results'], [])

    def test_browser_html_accept_header_does_not_break_public_list(self):
        response = self.client.get(
            '/api/v1/scholarships/',
            HTTP_ACCEPT='text/html',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_public_list_paginates_results(self):
        for index in range(21):
            self.create_scholarship(
                f'Published award {index}',
                is_published=True,
            )

        first_page = self.client.get('/api/v1/scholarships/')
        second_page = self.client.get(
            '/api/v1/scholarships/',
            {'page': 2},
        )

        self.assertEqual(first_page.status_code, status.HTTP_200_OK)
        self.assertEqual(first_page.data['count'], 21)
        self.assertEqual(len(first_page.data['results']), 20)
        self.assertIsNotNone(first_page.data['next'])
        self.assertIsNone(first_page.data['previous'])
        self.assertEqual(second_page.status_code, status.HTTP_200_OK)
        self.assertEqual(second_page.data['count'], 21)
        self.assertEqual(len(second_page.data['results']), 1)
        self.assertIsNone(second_page.data['next'])
        self.assertIsNotNone(second_page.data['previous'])

    def test_public_detail_hides_unpublished_scholarship(self):
        unpublished = self.create_scholarship(
            'Private draft',
            is_published=False,
        )

        response = self.client.get(
            f'/api/v1/scholarships/{unpublished.slug}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_public_detail_increments_view_count(self):
        scholarship = self.create_scholarship(
            'Published detail',
            is_published=True,
        )

        response = self.client.get(
            f'/api/v1/scholarships/{scholarship.slug}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        scholarship.refresh_from_db()
        self.assertEqual(scholarship.view_count, 1)

    def test_public_detail_excludes_internal_fields(self):
        scholarship = self.create_scholarship(
            'Public fields',
            is_published=True,
        )

        response = self.client.get(
            f'/api/v1/scholarships/{scholarship.slug}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('eligibility', response.data)
        self.assertIn('application_url', response.data)
        self.assertNotIn('contact_email', response.data)
        self.assertNotIn('application_count', response.data)
        self.assertNotIn('success_rate', response.data)
        self.assertNotIn('view_count', response.data)
        self.assertNotIn('is_published', response.data)

    def test_search_and_country_filter_apply_to_published_results(self):
        matching = self.create_scholarship(
            'Engineering award',
            is_published=True,
            country='Canada',
        )

        self.create_scholarship(
            'Arts award',
            is_published=True,
            country='Canada',
        )

        self.create_scholarship(
            'Hidden engineering award',
            is_published=False,
            country='Canada',
        )

        response = self.client.get(
            '/api/v1/scholarships/',
            {'search': 'Engineering', 'country': 'Canada'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['slug'], matching.slug)

    def test_global_filters_can_be_combined(self):
        matching = self.create_scholarship(
            'Global engineering scholarship',
            is_published=True,
            country='Canada',
        )
        matching.provider = 'Government of Canada'
        matching.provider_type = 'GOVERNMENT'
        matching.funding_type = 'FULLY_FUNDED'
        matching.nationality_eligibility = 'ALL'
        matching.fields = ['Engineering']
        matching.monthly_stipend_amount = 1200
        matching.tuition_coverage_percent = 100
        matching.required_english_tests = ['IELTS']
        matching.save()

        self.create_scholarship(
            'Different destination award',
            is_published=True,
            country='Japan',
        )

        filters = {
            'provider': 'government',
            'funding_type': 'FULLY_FUNDED',
            'field': 'engineering',
            'minimum_stipend': '1000',
            'minimum_tuition_coverage': '90',
            'english_test': 'ielts',
            'open_to_international': 'true',
        }
        for key, value in filters.items():
            single_filter_response = self.client.get(
                '/api/v1/scholarships/',
                {key: value},
            )
            self.assertEqual(
                single_filter_response.data['count'],
                1,
                f'{key}: {single_filter_response.data}',
            )
        response = self.client.get('/api/v1/scholarships/', filters)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1, response.data)
        result = response.data['results'][0]
        self.assertEqual(result['slug'], matching.slug)
        self.assertEqual(result['provider_type'], 'GOVERNMENT')
        self.assertEqual(result['funding_type'], 'FULLY_FUNDED')
        self.assertEqual(result['tuition_coverage_percent'], '100.00')

    def test_known_no_test_and_no_fee_are_distinct_from_unknown(self):
        scholarship = self.create_scholarship(
            'No English test and no fee award',
            is_published=True,
        )
        scholarship.required_english_tests = []
        scholarship.english_score_requirements = {}
        scholarship.application_fee = 0
        scholarship.save()
        unknown = self.create_scholarship(
            'Unknown English test and no fee award',
            is_published=True,
        )
        unknown.application_fee = 0
        unknown.save()

        response = self.client.get(
            '/api/v1/scholarships/',
            {
                'no_english_test': 'true',
                'has_application_fee': 'false',
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['slug'], scholarship.slug)

    def test_public_api_hides_scholarships_with_unverified_source_records(self):
        scholarship = self.create_scholarship(
            'Source-backed unpublished scholarship',
            is_published=False,
        )
        source = OpportunitySource.objects.create(
            name='Official scholarship source',
            organization='Example Organization',
            base_url='https://example.org/',
            source_type='OFFICIAL_PROVIDER',
            collection_method='API',
            is_active=True,
        )
        run = CollectionRun.objects.create(source=source)
        OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            scholarship=scholarship,
            source_record_key='source-backed-scholarship',
            official_source_url='https://example.org/scholarships/award/',
            source_title=scholarship.name,
            normalized_title=scholarship.name.lower(),
            normalized_organization=scholarship.provider.lower(),
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
        )
        Scholarship.objects.filter(pk=scholarship.pk).update(is_published=True)

        response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

    def test_public_api_hides_published_scholarships_without_source_records(self):
        scholarship = self.create_scholarship(
            'Published scholarship without evidence',
            is_published=False,
        )
        Scholarship.objects.filter(pk=scholarship.pk).update(is_published=True)

        response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

    def test_public_api_hides_scholarships_with_mismatched_source_deadlines(self):
        scholarship = self.create_scholarship(
            'Scholarship with stale source deadline',
            is_published=True,
        )
        source_record = scholarship.source_records.get()
        OpportunitySourceRecord.objects.filter(pk=source_record.pk).update(
            normalized_deadline=scholarship.application_deadline - timedelta(days=1),
        )

        response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

    def test_read_only_diagnostic_reports_counts_without_changing_records(self):
        scholarship = self.create_scholarship(
            'Unpublished diagnostic award',
            is_published=False,
        )
        output = StringIO()

        call_command('diagnose_scholarships', stdout=output)

        scholarship.refresh_from_db()
        self.assertIn('Total: 1', output.getvalue())
        self.assertIn('Published: 0', output.getvalue())
        self.assertFalse(scholarship.is_published)

    def test_public_nationality_filter_does_not_treat_unknown_as_universal(self):
        unknown = self.create_scholarship(
            'Unconfirmed nationality award',
            is_published=True,
        )
        response = self.client.get(
            '/api/v1/scholarships/',
            {'nationality': 'ET'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)

        unknown.nationality_eligibility = 'ALL'
        unknown.save()
        response = self.client.get(
            '/api/v1/scholarships/',
            {'nationality': 'ET'},
        )
        self.assertEqual(response.data['count'], 1)

    def test_invalid_nationality_filter_is_rejected(self):
        response = self.client.get(
            '/api/v1/scholarships/',
            {'nationality': 'ETH'},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_expired_scholarships_are_hidden(self):
        scholarship = self.create_scholarship(
            'Expired award',
            is_published=True,
        )
        Scholarship.objects.filter(pk=scholarship.pk).update(
            application_deadline=date.today() - timedelta(days=1),
        )

        response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)


class ScholarshipNationalityValidationTests(APITestCase):
    """Tests for global scholarship nationality validation."""

    def setUp(self):
        Country.objects.create(
            code='ET',
            name='Ethiopia',
            is_active=True,
        )
        Country.objects.create(
            code='US',
            name='United States',
            is_active=True,
        )
        Country.objects.create(
            code='GB',
            name='United Kingdom',
            is_active=True,
        )
        Country.objects.create(
            code='CA',
            name='Canada',
            is_active=False,
        )

        self.scholarship = Scholarship.objects.create(
            name='Global Test Scholarship',
            description='Test scholarship description',
            provider='Gofer test provider',
            country='United Kingdom',
            type='FULL',
            level='GRADUATE',
            amount=1000,
            application_deadline=date.today() + timedelta(days=90),
        )

    def validate_data(self, data):
        serializer = ScholarshipDetailSerializer(
            instance=self.scholarship,
            data=data,
            partial=True,
        )

        is_valid = serializer.is_valid()

        return serializer, is_valid

    def test_valid_lowercase_country_codes_are_normalized(self):
        serializer, is_valid = self.validate_data({
            'target_countries': ['et', 'us'],
            'nationality_eligibility': 'SPECIFIC',
        })

        self.assertTrue(is_valid, serializer.errors)
        self.assertEqual(
            serializer.validated_data['target_countries'],
            ['ET', 'US'],
        )

    def test_unknown_country_code_is_rejected(self):
        serializer, is_valid = self.validate_data({
            'target_countries': ['ZZ'],
            'nationality_eligibility': 'SPECIFIC',
        })

        self.assertFalse(is_valid)
        self.assertIn('target_countries', serializer.errors)

    def test_inactive_country_code_is_rejected(self):
        serializer, is_valid = self.validate_data({
            'target_countries': ['CA'],
            'nationality_eligibility': 'SPECIFIC',
        })

        self.assertFalse(is_valid)
        self.assertIn('target_countries', serializer.errors)

    def test_residence_eligibility_requires_active_structured_country_codes(self):
        serializer, is_valid = self.validate_data({
            'residence_eligibility': 'SPECIFIC',
            'eligible_residence_countries': ['US'],
        })

        self.assertTrue(is_valid, serializer.errors)
        self.assertEqual(
            serializer.validated_data['eligible_residence_countries'],
            ['US'],
        )

        serializer, is_valid = self.validate_data({
            'residence_eligibility': 'SPECIFIC',
            'eligible_residence_countries': ['ZZ'],
        })
        self.assertFalse(is_valid)
        self.assertIn('eligible_residence_countries', serializer.errors)

    def test_duplicate_country_codes_are_rejected(self):
        serializer, is_valid = self.validate_data({
            'target_countries': ['ET', 'ET'],
            'nationality_eligibility': 'SPECIFIC',
        })

        self.assertFalse(is_valid)
        self.assertIn('target_countries', serializer.errors)

    def test_specific_eligibility_requires_at_least_one_country(self):
        serializer, is_valid = self.validate_data({
            'target_countries': [],
            'nationality_eligibility': 'SPECIFIC',
        })

        self.assertFalse(is_valid)
        self.assertIn('target_countries', serializer.errors)

    def test_country_cannot_be_both_eligible_and_excluded(self):
        serializer, is_valid = self.validate_data({
            'target_countries': ['ET'],
            'excluded_countries': ['ET'],
            'nationality_eligibility': 'SPECIFIC',
        })

        self.assertFalse(is_valid)
        self.assertIn('excluded_countries', serializer.errors)

    def test_all_nationalities_can_have_explicit_exclusions(self):
        serializer, is_valid = self.validate_data({
            'target_countries': [],
            'excluded_countries': ['ET'],
            'nationality_eligibility': 'ALL',
        })

        self.assertTrue(is_valid, serializer.errors)
        self.assertEqual(
            serializer.validated_data['nationality_eligibility'],
            'ALL',
        )
        self.assertEqual(
            serializer.validated_data['excluded_countries'],
            ['ET'],
        )

    def test_not_confirmed_does_not_imply_all_nationalities(self):
        serializer, is_valid = self.validate_data({
            'target_countries': [],
            'excluded_countries': [],
            'nationality_eligibility': 'NOT_CONFIRMED',
        })

        self.assertTrue(is_valid, serializer.errors)
        self.assertEqual(
            serializer.validated_data['nationality_eligibility'],
            'NOT_CONFIRMED',
        )


class EligibleScholarshipsApiTests(APITestCase):
    """Tests for personalized matching against confirmed profile data."""

    url = '/api/v1/scholarships/eligible-for-me/'

    def setUp(self):
        self.user = User.objects.create_user(
            email='matching-student@example.com',
            password='TestPassword123!',
            first_name='Matching',
            last_name='Student',
        )
        self.user.role = 'STUDENT'
        self.user.save(update_fields=['role'])
        self.client.force_authenticate(user=self.user)

        self.ethiopia = Country.objects.create(
            code='ET',
            name='Ethiopia',
            is_active=True,
        )
        self.united_states = Country.objects.create(
            code='US',
            name='United States',
            is_active=True,
        )
        self.profile, _ = StudentProfile.objects.get_or_create(user=self.user)
        self.profile.nationality_country = self.ethiopia
        self.profile.target_degree_level = "Master's"
        self.profile.gpa = '3.50'
        self.profile.field_of_study = 'Computer Science'
        self.profile.save()

    def create_scholarship(self, name, **overrides):
        should_publish = overrides.get('is_published', True)
        fields = {
            'name': name,
            'description': f'{name} description',
            'provider': 'Matching test provider',
            'country': 'United Kingdom',
            'type': 'FULL',
            'level': 'POSTGRADUATE',
            'amount': 1000,
            'application_deadline': date.today() + timedelta(days=30),
            'application_url': 'https://matching.example.org/apply/',
            'is_published': False,
            'status': 'OPEN',
            'nationality_eligibility': 'ALL',
            'residence_eligibility': 'ALL',
            'required_skills': [],
            'required_english_tests': [],
            'english_score_requirements': {},
        }
        fields.update(overrides)
        fields['is_published'] = False
        scholarship = Scholarship.objects.create(**fields)

        if (
            should_publish
            and scholarship.application_deadline >= date.today()
            and scholarship.status in ('OPEN', 'UPCOMING')
        ):
            verifier = User.objects.create_user(
                email=f'verifier-{scholarship.pk}@example.org',
                password='SecurePassword123!',
                role='ADMIN',
            )
            source = OpportunitySource.objects.create(
                name=f'Official matching source {scholarship.pk}',
                organization=scholarship.provider,
                base_url=f'https://{scholarship.pk}.matching.example.org/',
                source_type='UNIVERSITY',
                collection_method='API',
                is_active=True,
            )
            run = CollectionRun.objects.create(source=source)
            OpportunitySourceRecord.objects.create(
                source=source,
                collection_run=run,
                scholarship=scholarship,
                source_record_key=f'matching-scholarship-{scholarship.pk}',
                official_source_url=f'https://{scholarship.pk}.matching.example.org/award/',
                official_application_url=scholarship.application_url,
                source_title=scholarship.name,
                normalized_title=scholarship.name.lower(),
                normalized_organization=scholarship.provider.lower(),
                normalized_deadline=scholarship.application_deadline,
                source_payload={'title': scholarship.name},
                content_hash='c' * 64,
                identity_fingerprint='d' * 64,
                verification_status='VERIFIED',
                verified_at=timezone.now(),
                verified_by=verifier,
            )
            scholarship.is_published = True
            scholarship.save()

        return scholarship

    def test_endpoint_returns_eligible_not_eligible_and_unverified_results(self):
        eligible = self.create_scholarship(
            'Eligible award',
            required_gpa='3.00',
            fields=['Computer Science'],
        )
        not_eligible = self.create_scholarship(
            'Nationality restricted award',
            nationality_eligibility='SPECIFIC',
            target_countries=['US'],
        )
        needs_verification = self.create_scholarship(
            'Unconfirmed award',
            nationality_eligibility='NOT_CONFIRMED',
            required_gpa='3.00',
            fields=['Computer Science'],
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = {
            result['scholarship']['slug']: result['match']
            for result in response.data['results']
        }
        self.assertEqual(response.data['count'], 3)
        self.assertEqual(results[eligible.slug]['status'], 'ELIGIBLE')
        self.assertEqual(results[eligible.slug]['match_percentage'], 100)
        self.assertEqual(
            results[not_eligible.slug]['status'],
            'NOT_ELIGIBLE',
        )
        self.assertEqual(
            results[needs_verification.slug]['status'],
            'NEEDS_VERIFICATION',
        )
        self.assertIn(
            'nationality_eligibility',
            results[needs_verification.slug]['needs_verification'],
        )

    def test_unknown_english_and_skill_requirements_need_verification_not_rejection(self):
        scholarship = self.create_scholarship(
            'Unknown language requirement award',
            required_english_tests=None,
            english_score_requirements=None,
            required_skills=None,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        match = response.data['results'][0]['match']
        self.assertEqual(
            response.data['results'][0]['scholarship']['slug'],
            scholarship.slug,
        )
        self.assertEqual(match['status'], 'NEEDS_VERIFICATION')
        self.assertIn('english_test_requirements', match['needs_verification'])
        self.assertIn('required_skills', match['needs_verification'])
        self.assertLess(match['match_confidence'], 100)

    def test_country_preference_changes_match_score_without_declaring_ineligibility(self):
        self.profile.target_countries = ['Canada']
        self.profile.save(update_fields=['target_countries'])
        scholarship = self.create_scholarship('Different preference award')

        response = self.client.get(self.url)

        match = response.data['results'][0]['match']
        self.assertEqual(
            response.data['results'][0]['scholarship']['slug'],
            scholarship.slug,
        )
        self.assertEqual(match['status'], 'ELIGIBLE')
        self.assertLess(match['match_percentage'], 100)
        self.assertIn(
            'The destination is outside your saved country preferences.',
            match['reasons'],
        )

    def test_funding_preference_increases_match_without_becoming_eligibility_rule(self):
        self.profile.funding_preferences = ['FULLY_FUNDED']
        self.profile.save(update_fields=['funding_preferences'])
        scholarship = self.create_scholarship(
            'Funding preference award',
            funding_type='FULLY_FUNDED',
        )

        response = self.client.get(self.url)

        match = response.data['results'][0]['match']
        self.assertEqual(
            response.data['results'][0]['scholarship']['slug'],
            scholarship.slug,
        )
        self.assertEqual(match['status'], 'ELIGIBLE')
        self.assertIn('funding_preference', match['matched_criteria'])

        scholarship.funding_type = 'PARTIALLY_FUNDED'
        scholarship.save(update_fields=['funding_type'])
        response = self.client.get(self.url)
        match = response.data['results'][0]['match']
        self.assertEqual(match['status'], 'ELIGIBLE')
        self.assertIn(
            'The funding type is outside your saved funding preferences.',
            match['reasons'],
        )

    def test_unknown_funding_type_requests_verification_without_rejection(self):
        self.profile.funding_preferences = ['FULLY_FUNDED']
        self.profile.save(update_fields=['funding_preferences'])
        self.create_scholarship(
            'Unknown funding award',
            funding_type='UNKNOWN',
        )

        response = self.client.get(self.url)
        match = response.data['results'][0]['match']
        self.assertEqual(match['status'], 'NEEDS_VERIFICATION')
        self.assertIn('funding_type', match['needs_verification'])

    def test_residence_restrictions_use_structured_profile_country(self):
        self.profile.residence_country = self.united_states
        self.profile.save(update_fields=['residence_country'])
        scholarship = self.create_scholarship(
            'Residence-limited award',
            residence_eligibility='SPECIFIC',
            eligible_residence_countries=['US'],
        )

        response = self.client.get(self.url)
        self.assertEqual(
            response.data['results'][0]['match']['status'],
            'ELIGIBLE',
        )

        scholarship.eligible_residence_countries = ['ET']
        scholarship.save()
        response = self.client.get(self.url)
        match = response.data['results'][0]['match']
        self.assertEqual(match['status'], 'NOT_ELIGIBLE')
        self.assertIn(
            'Your country of residence is not in the eligible country list.',
            match['reasons'],
        )

    def test_endpoint_only_includes_published_open_and_not_expired(self):
        published_open = self.create_scholarship('Current award')
        self.create_scholarship(
            'Unpublished award',
            is_published=False,
        )
        self.create_scholarship(
            'Upcoming award',
            status='UPCOMING',
        )
        self.create_scholarship(
            'Expired award',
            application_deadline=date.today() - timedelta(days=1),
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['scholarship']['slug'],
            published_open.slug,
        )

    def test_legacy_nationality_text_is_not_treated_as_verified(self):
        self.profile.nationality_country = None
        self.profile.nationality = 'Ethiopia'
        self.profile.save(update_fields=['nationality_country', 'nationality'])
        scholarship = self.create_scholarship(
            'Specific nationality award',
            nationality_eligibility='SPECIFIC',
            target_countries=['ET'],
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        match = response.data['results'][0]['match']
        self.assertEqual(match['status'], 'NEEDS_VERIFICATION')
        self.assertIn('nationality', match['needs_verification'])
        self.assertEqual(
            response.data['results'][0]['scholarship']['slug'],
            scholarship.slug,
        )

    def test_missing_structured_profile_data_is_reported_for_verification(self):
        self.profile.nationality_country = None
        self.profile.target_degree_level = ''
        self.profile.gpa = None
        self.profile.field_of_study = ''
        self.profile.save(update_fields=[
            'nationality_country',
            'target_degree_level',
            'gpa',
            'field_of_study',
        ])
        scholarship = self.create_scholarship(
            'Complete profile award',
            nationality_eligibility='SPECIFIC',
            target_countries=['ET'],
            required_gpa='3.00',
            fields=['Computer Science'],
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        result = response.data['results'][0]
        self.assertEqual(result['scholarship']['slug'], scholarship.slug)
        self.assertEqual(
            result['match']['status'],
            'NEEDS_VERIFICATION',
            result['match'],
        )
        self.assertCountEqual(
            result['match']['needs_verification'],
            ['nationality', 'target_degree_level', 'gpa', 'field_of_study'],
        )

    def test_malformed_structured_eligibility_requires_verification(self):
        scholarship = self.create_scholarship(
            'Malformed criteria award',
            nationality_eligibility='SPECIFIC',
            target_countries=['ET', {'invalid': 'country'}],
            fields=['Computer Science', 42],
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        result = response.data['results'][0]
        self.assertEqual(result['scholarship']['slug'], scholarship.slug)
        self.assertEqual(
            result['match']['status'],
            'NEEDS_VERIFICATION',
        )
        self.assertCountEqual(
            result['match']['needs_verification'],
            ['target_countries', 'fields'],
        )

    def test_endpoint_requires_student_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_endpoint_rejects_non_student_accounts(self):
        self.user.role = 'CONSULTANT'
        self.user.save(update_fields=['role'])

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class ScholarshipVisibilityFixSafetyTests(SimpleTestCase):
    def test_legacy_fix_command_refuses_to_mutate_scholarships(self):
        with self.assertRaisesMessage(CommandError, 'disabled'):
            call_command('fix_scholarship_visibility')


@override_settings(
    DEBUG=True,
    LOCAL_SCHOLARSHIP_PREVIEW_ENABLED=True,
)
class LocalScholarshipSourcePreviewTests(APITestCase):
    url = '/api/v1/scholarships/preview-records/'

    def setUp(self):
        self.source = OpportunitySource.objects.create(
            name='Local preview source',
            organization='Example official provider',
            base_url='https://provider.example.org/',
            source_type='UNIVERSITY',
            collection_method='API',
            collection_config={'target': 'scholarship'},
            is_active=True,
        )
        self.collection_run = CollectionRun.objects.create(source=self.source)

    def create_source_record(self, key, title, verification_status):
        return OpportunitySourceRecord.objects.create(
            source=self.source,
            collection_run=self.collection_run,
            source_record_key=key,
            official_source_url=f'https://provider.example.org/{key}/',
            source_title=title,
            normalized_title=title.lower(),
            normalized_organization='example official provider',
            source_payload={'record_kind': 'PROGRAM_REFERENCE'},
            content_hash='c' * 64,
            identity_fingerprint=key.encode().hex().ljust(64, '0')[:64],
            verification_status=verification_status,
        )

    def test_preview_includes_pending_records_but_public_list_stays_empty(self):
        self.create_source_record(
            'pending-program',
            'Pending program reference',
            'NEEDS_REVIEW',
        )
        self.create_source_record(
            'rejected-program',
            'Rejected program reference',
            'REJECTED',
        )

        response = self.client.get(self.url)
        public_response = self.client.get('/api/v1/scholarships/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['title'],
            'Pending program reference',
        )
        self.assertEqual(
            response.data['results'][0]['record_kind'],
            'PROGRAM_REFERENCE',
        )
        self.assertNotIn(
            'official_source_url',
            response.data['results'][0],
        )
        self.assertEqual(public_response.data['count'], 0)

    def test_preview_is_hidden_when_development_flag_is_disabled(self):
        with self.settings(LOCAL_SCHOLARSHIP_PREVIEW_ENABLED=False):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_preview_is_hidden_from_non_loopback_clients(self):
        response = self.client.get(
            self.url,
            REMOTE_ADDR='203.0.113.8',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ManualScholarshipAdminTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='manual-admin@example.org',
            password='SecurePassword123!',
            role='ADMIN',
            is_staff=True,
        )
        self.model_admin = ScholarshipAdmin(Scholarship, AdminSite())

    def test_new_admin_form_requires_official_source_url(self):
        form = ScholarshipAdminForm()

        self.assertTrue(form.fields['official_source_url'].required)

    def test_manual_entry_creates_unverified_source_and_stays_unpublished(self):
        request = RequestFactory().post('/admin/')
        request.user = self.admin_user
        request.session = {}
        request._messages = FallbackStorage(request)
        scholarship = Scholarship(
            name='Manual Global Award',
            provider='Manual Provider',
            application_deadline=date.today() + timedelta(days=90),
            application_url='https://manual-provider.example.org/apply/',
            is_published=True,
        )
        form = SimpleNamespace(cleaned_data={
            'official_source_url': (
                'https://manual-provider.example.org/scholarships/award/'
            ),
        })

        self.model_admin.save_model(request, scholarship, form, change=False)

        scholarship.refresh_from_db()
        source_record = scholarship.source_records.get()
        self.assertFalse(scholarship.is_published)
        self.assertEqual(source_record.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(
            source_record.official_source_url,
            'https://manual-provider.example.org/scholarships/award',
        )
        self.assertEqual(
            source_record.official_application_url,
            scholarship.application_url,
        )
        self.assertTrue(source_record.source.is_active)

        source_record.verification_status = 'VERIFIED'
        source_record.verified_at = timezone.now()
        source_record.verified_by = self.admin_user
        source_record.save()
        scholarship.is_published = True
        scholarship.save()
        scholarship.refresh_from_db()
        self.assertTrue(scholarship.is_published)
