from datetime import date, timedelta
from unittest.mock import patch

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import SecurityAuditEvent, User
from apps.consultations.models import Consultation
from apps.opportunities.models import (
    CollectionRun,
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.services.models import Service


class AdminManagementApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='admin.management@example.com',
            password='Strong-Test-Password-123!',
            role='ADMIN',
            is_staff=True,
        )
        self.superadmin = User.objects.create_superuser(
            email='super.management@example.com',
            password='Strong-Test-Password-123!',
        )
        self.student = User.objects.create_user(
            email='student.management@example.com',
            password='Strong-Test-Password-123!',
        )
        self.consultant = User.objects.create_user(
            email='consultant.management@example.com',
            password='Strong-Test-Password-123!',
            role='CONSULTANT',
        )
        self.client.force_authenticate(user=self.admin)

    def create_source(self, **overrides):
        values = {
            'name': 'Official opportunity source',
            'organization': 'Public Research Organization',
            'base_url': 'https://official.example.org/opportunities',
            'source_type': 'ORGANIZATION',
            'collection_method': 'RSS',
            'collection_config': {'target': 'opportunity'},
            'is_active': True,
        }
        values.update(overrides)
        return OpportunitySource.objects.create(**values)

    def create_opportunity(self, **overrides):
        values = {
            'title': 'Research Fellowship',
            'description': 'Research project opportunity.',
            'organization': 'Public Research Organization',
            'category': 'FELLOWSHIP',
            'application_deadline': date.today() + timedelta(days=30),
            'application_url': 'https://official.example.org/apply',
            'official_website': 'https://official.example.org',
        }
        values.update(overrides)
        return Opportunity.objects.create(**values)

    def test_non_admin_cannot_access_management_endpoints(self):
        paths = (
            '/api/v1/opportunities/admin/sources/',
            '/api/v1/opportunities/admin/collection-runs/',
            '/api/v1/services/admin/',
            '/api/v1/consultations/admin/',
            '/api/v1/applications/admin/reports/',
        )
        for user in (self.student, self.consultant):
            self.client.force_authenticate(user=user)
            for path in paths:
                with self.subTest(user=user.role, path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=None)
        for path in paths:
            with self.subTest(user='guest', path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.superadmin)
        for path in paths:
            with self.subTest(user='SUPERADMIN', path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_admin_can_create_update_and_collect_source(self):
        response = self.client.post(
            '/api/v1/opportunities/admin/sources/',
            {
                'name': 'Official research feed',
                'organization': 'Research Organization',
                'base_url': 'https://research.example.org/feed',
                'source_type': 'ORGANIZATION',
                'collection_method': 'RSS',
                'collection_config': {'target': 'opportunity'},
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        source_id = response.data['id']
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                action='ADMIN_SOURCE_CREATED',
                actor=self.admin,
            ).exists()
        )

        updated = self.client.patch(
            f'/api/v1/opportunities/admin/sources/{source_id}/',
            {'is_active': False},
            format='json',
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertFalse(updated.data['is_active'])

        disabled_collect = self.client.post(
            f'/api/v1/opportunities/admin/sources/{source_id}/collect/',
            {},
            format='json',
        )
        self.assertEqual(disabled_collect.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.patch(
            f'/api/v1/opportunities/admin/sources/{source_id}/',
            {'is_active': True},
            format='json',
        )
        with patch(
            'apps.opportunities.services.opportunity_collector.collect_opportunity_source'
        ) as collect:
            run = CollectionRun.objects.create(source_id=source_id)
            collect.return_value = run
            collected = self.client.post(
                f'/api/v1/opportunities/admin/sources/{source_id}/collect/',
                {},
                format='json',
            )
        self.assertEqual(collected.status_code, status.HTTP_200_OK)
        self.assertEqual(collected.data['id'], str(run.pk))
        collect.assert_called_once()

    def test_source_configuration_never_returns_secret_values(self):
        source = self.create_source(
            collection_config={
                'target': 'opportunity',
                'api_token': 'test-only-secret',
            },
        )
        response = self.client.get(
            f'/api/v1/opportunities/admin/sources/{source.pk}/'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['collection_config']['api_token'],
            '[REDACTED]',
        )

        updated = self.client.patch(
            f'/api/v1/opportunities/admin/sources/{source.pk}/',
            {'collection_config': response.data['collection_config']},
            format='json',
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        source.refresh_from_db()
        self.assertEqual(
            source.collection_config['api_token'],
            'test-only-secret',
        )

    def test_admin_can_verify_publish_and_reject_opportunity_source_record(self):
        source = self.create_source()
        opportunity = self.create_opportunity()
        run = CollectionRun.objects.create(source=source)
        record = OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            opportunity=opportunity,
            source_record_key='research-fellowship-1',
            official_source_url='https://official.example.org/fellowship',
            official_application_url=opportunity.application_url,
            source_title=opportunity.title,
            normalized_title=opportunity.title,
            normalized_organization=opportunity.organization,
            normalized_deadline=opportunity.application_deadline,
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
            source_payload={'record_kind': 'OPPORTUNITY'},
        )

        verified = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.assertEqual(verified.data['verification_status'], 'VERIFIED')
        self.assertEqual(verified.data['verified_by_name'], self.admin.get_full_name())

        published = self.client.patch(
            f'/api/v1/opportunities/{opportunity.slug}/',
            {'is_published': True},
            format='json',
        )
        self.assertEqual(published.status_code, status.HTTP_200_OK)
        self.assertTrue(published.data['is_published'])

        rejected = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/reject/',
            {},
            format='json',
        )
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.assertEqual(rejected.data['verification_status'], 'REJECTED')
        opportunity.refresh_from_db()
        self.assertFalse(opportunity.is_published)

    @patch(
        'apps.opportunities.services.opportunity_collector._robots_allowed',
        return_value=True,
    )
    @patch(
        'apps.opportunities.services.opportunity_collector._fetch_https',
        return_value=(
            b'<rss><channel><item>'
            b'<title>Collected Public Fellowship</title>'
            b'<guid>collected-public-fellowship</guid>'
            b'<link>https://official.example.org/fellowship</link>'
            b'<application_url>https://official.example.org/apply</application_url>'
            b'<application_deadline>2031-01-01</application_deadline>'
            b'<description>Official fellowship details.</description>'
            b'</item></channel></rss>'
        ),
    )
    def test_collection_to_review_publication_and_archive_workflow(
        self,
        _fetch,
        _robots,
    ):
        source = self.create_source(
            name='Official fellowship feed',
            base_url='https://official.example.org/feed.xml',
            collection_config={
                'target': 'opportunity',
                'category': 'FELLOWSHIP',
            },
            is_active=False,
        )
        enabled = self.client.patch(
            f'/api/v1/opportunities/admin/sources/{source.pk}/',
            {'is_active': True},
            format='json',
        )
        self.assertEqual(enabled.status_code, status.HTTP_200_OK)
        self.assertTrue(enabled.data['is_active'])

        collected = self.client.post(
            f'/api/v1/opportunities/admin/sources/{source.pk}/collect/',
            {},
            format='json',
        )
        self.assertEqual(collected.status_code, status.HTTP_200_OK)
        self.assertEqual(collected.data['status'], 'SUCCEEDED')
        self.assertEqual(collected.data['records_created'], 1)

        opportunity = Opportunity.objects.get(
            title='Collected Public Fellowship',
        )
        record = OpportunitySourceRecord.objects.get(
            source=source,
            opportunity=opportunity,
        )
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertFalse(opportunity.is_published)
        self.assertEqual(
            self.client.get('/api/v1/opportunities/admin/collection-runs/').data[
                'count'
            ],
            1,
        )

        public_client = APIClient()
        self.assertEqual(
            public_client.get('/api/v1/opportunities/').data['count'],
            0,
        )
        verified = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.assertEqual(verified.data['verification_status'], 'VERIFIED')

        published = self.client.patch(
            f'/api/v1/opportunities/{opportunity.slug}/',
            {'is_published': True},
            format='json',
        )
        self.assertEqual(published.status_code, status.HTTP_200_OK)
        visible = public_client.get('/api/v1/opportunities/')
        self.assertEqual(visible.status_code, status.HTTP_200_OK)
        self.assertEqual(visible.data['count'], 1)
        self.assertEqual(
            visible.data['results'][0]['application_url'],
            'https://official.example.org/apply',
        )

        archived = self.client.post(
            f'/api/v1/opportunities/{opportunity.slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(archived.status_code, status.HTTP_200_OK)
        self.assertEqual(archived.data['status'], 'ARCHIVED')
        self.assertFalse(archived.data['is_published'])
        self.assertEqual(
            public_client.get('/api/v1/opportunities/').data['count'],
            0,
        )

    def test_verified_opportunity_publish_edit_and_public_visibility(self):
        source = self.create_source()
        opportunity = self.create_opportunity(
            title='Public Research Fellowship',
            organization='Public Research Organization',
        )
        run = CollectionRun.objects.create(source=source)
        record = OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            opportunity=opportunity,
            source_record_key='public-research-fellowship',
            official_source_url='https://official.example.org/fellowship',
            official_application_url=opportunity.application_url,
            source_title=opportunity.title,
            normalized_title=opportunity.title.casefold(),
            normalized_organization=opportunity.organization.casefold(),
            normalized_deadline=opportunity.application_deadline,
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
            source_payload={'record_kind': 'OPPORTUNITY'},
        )
        unpublished = self.create_opportunity(
            title='Unpublished Research Fellowship',
            organization='Another Research Organization',
        )

        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get('/api/v1/opportunities/').data['count'],
            0,
        )
        self.assertEqual(
            self.client.get(f'/api/v1/opportunities/{opportunity.slug}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=self.admin)
        verified = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        published = self.client.patch(
            f'/api/v1/opportunities/{opportunity.slug}/',
            {'is_published': True},
            format='json',
        )
        self.assertEqual(published.status_code, status.HTTP_200_OK)
        self.assertTrue(published.data['is_published'])

        edited = self.client.patch(
            f'/api/v1/opportunities/{opportunity.slug}/',
            {'description': 'Updated official programme description.'},
            format='json',
        )
        self.assertEqual(edited.status_code, status.HTTP_200_OK)
        self.assertEqual(
            edited.data['description'],
            'Updated official programme description.',
        )

        self.client.force_authenticate(user=None)
        public_list = self.client.get(
            '/api/v1/opportunities/',
            {'search': 'Public Research Fellowship', 'category': 'FELLOWSHIP'},
        )
        self.assertEqual(public_list.status_code, status.HTTP_200_OK)
        self.assertEqual(public_list.data['count'], 1)
        public_record = public_list.data['results'][0]
        self.assertEqual(public_record['slug'], opportunity.slug)
        self.assertEqual(
            public_record['application_url'],
            opportunity.application_url,
        )
        self.assertEqual(
            public_record['verified_sources'][0]['organization'],
            source.organization,
        )
        detail = self.client.get(
            f'/api/v1/opportunities/{opportunity.slug}/',
        )
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data['description'], 'Updated official programme description.')
        self.assertNotIn(
            unpublished.slug,
            {item['slug'] for item in public_list.data['results']},
        )

        self.client.force_authenticate(user=self.admin)
        archived = self.client.post(
            f'/api/v1/opportunities/{opportunity.slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(archived.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(f'/api/v1/opportunities/{opportunity.slug}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get('/api/v1/opportunities/').data['count'],
            0,
        )

    def test_admin_opportunity_list_filters_by_source_and_verification(self):
        source = self.create_source()
        opportunity = self.create_opportunity()
        other = self.create_opportunity(
            title='Another Research Role',
            organization='Another Organization',
        )
        run = CollectionRun.objects.create(source=source)
        record = OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            opportunity=opportunity,
            source_record_key='filtered-record',
            official_source_url='https://official.example.org/filtered',
            official_application_url=opportunity.application_url,
            source_title=opportunity.title,
            normalized_title=opportunity.title,
            normalized_organization=opportunity.organization,
            normalized_deadline=opportunity.application_deadline,
            content_hash='c' * 64,
            identity_fingerprint='d' * 64,
            source_payload={'record_kind': 'OPPORTUNITY'},
        )

        filtered = self.client.get(
            '/api/v1/opportunities/',
            {'source': str(source.pk), 'verification_status': 'DISCOVERED'},
        )
        listed_ids = {row['id'] for row in filtered.data['results']}
        self.assertEqual(listed_ids, {str(opportunity.pk)})
        self.assertEqual(filtered.data['results'][0]['source_records'][0]['id'], str(record.pk))

        no_match = self.client.get(
            '/api/v1/opportunities/',
            {'source': str(source.pk), 'verification_status': 'REJECTED'},
        )
        self.assertEqual(no_match.data['count'], 0)
        self.assertNotIn(str(other.pk), listed_ids)

    def test_admin_can_archive_opportunity_without_exposing_it_publicly(self):
        opportunity = self.create_opportunity()

        self.client.force_authenticate(user=self.student)
        denied = self.client.post(
            f'/api/v1/opportunities/{opportunity.slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        archived = self.client.post(
            f'/api/v1/opportunities/{opportunity.slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(archived.status_code, status.HTTP_200_OK)
        self.assertEqual(archived.data['status'], 'ARCHIVED')
        self.assertFalse(archived.data['is_published'])
        self.assertTrue(
            Opportunity.objects.filter(pk=opportunity.pk, status='ARCHIVED').exists()
        )
        self.client.force_authenticate(user=None)
        public_list = self.client.get('/api/v1/opportunities/')
        self.assertNotIn(
            opportunity.slug,
            {item['slug'] for item in public_list.data['results']},
        )

    def test_service_management_and_reports_are_api_backed_and_audited(self):
        created = self.client.post(
            '/api/v1/services/admin/',
            {
                'title': 'Application review',
                'description': 'Review application materials.',
                'short_description': 'A focused review service.',
                'category': 'APPLICATION',
                'price': '25.00',
                'currency': 'usd',
                'features': ['Document review'],
            },
            format='json',
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data['currency'], 'USD')
        service_id = created.data['id']
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                action='ADMIN_SERVICE_CREATED',
                actor=self.admin,
            ).exists()
        )

        deactivated = self.client.patch(
            f'/api/v1/services/admin/{service_id}/',
            {'is_active': False},
            format='json',
        )
        self.assertEqual(deactivated.status_code, status.HTTP_200_OK)
        self.assertFalse(deactivated.data['is_active'])
        self.assertEqual(Service.objects.get(pk=service_id).is_active, False)

        report = self.client.get('/api/v1/applications/admin/reports/')
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertIn('saved_opportunities', report.data)
        self.assertIn('success_rate', report.data['collections'])

        exported = self.client.get('/api/v1/applications/admin/reports/export/')
        self.assertEqual(exported.status_code, status.HTTP_200_OK)
        self.assertIn('text/csv', exported['Content-Type'])

    def test_consultation_assignment_and_status_updates_are_audited(self):
        service = Service.objects.create(
            title='Consultation service',
            description='Support service.',
            category='CONSULTATION',
            price='0.00',
        )
        consultation = Consultation.objects.create(
            student=self.student,
            consultant=self.consultant,
            service=service,
            title='Study plan consultation',
            scheduled_date=date.today() + timedelta(days=3),
            scheduled_time='10:00',
        )

        response = self.client.patch(
            f'/api/v1/consultations/admin/{consultation.pk}/',
            {'status': 'CONFIRMED'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'CONFIRMED')
        self.assertNotIn('meeting_password', response.data)
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                action='ADMIN_CONSULTATION_UPDATED',
                actor=self.admin,
            ).exists()
        )

    def test_admin_user_search_and_profile_changes_are_audited(self):
        response = self.client.get(
            '/api/v1/auth/users/',
            {'search': 'student.management@example.com', 'role': 'STUDENT'},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

        updated = self.client.patch(
            f'/api/v1/auth/users/{self.student.pk}/',
            {'first_name': 'Updated'},
            format='json',
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                action='USER_PROFILE_UPDATED',
                target=self.student,
            ).exists()
        )

    def test_activity_log_remains_superadmin_only(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.get('/api/v1/auth/security/audit/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.superadmin)
        self.assertEqual(
            self.client.get('/api/v1/auth/security/audit/').status_code,
            status.HTTP_200_OK,
        )
