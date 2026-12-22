from datetime import date, timedelta

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import SecurityAuditEvent, User
from apps.opportunities.models import OpportunitySourceRecord
from .models import Scholarship


class ScholarshipAdminApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='scholarship-admin@example.com',
            password='Strong-Test-Password-123!',
            role='ADMIN',
            is_staff=True,
        )
        self.student = User.objects.create_user(
            email='scholarship-student@example.com',
            password='Strong-Test-Password-123!',
        )

    def create_scholarship(self):
        return self.client.post(
            '/api/v1/scholarships/admin/',
            {
                'name': 'Verified Test Scholarship',
                'description': 'A test award.',
                'provider': 'Test Provider',
                'country': 'Ethiopia',
                'type': 'FULL',
                'level': 'GRADUATE',
                'status': 'OPEN',
                'application_deadline': (
                    date.today() + timedelta(days=30)
                ).isoformat(),
                'application_url': 'https://provider.example.org/apply/',
                'website_url': 'https://provider.example.org/',
                'source_url': 'https://provider.example.org/award/',
            },
            format='json',
        )

    def test_scholarship_admin_routes_are_protected(self):
        self.client.force_authenticate(user=self.student)
        response = self.client.get('/api/v1/scholarships/admin/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=None)
        response = self.client.get('/api/v1/scholarships/admin/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_requires_official_source_and_starts_unpublished(self):
        self.client.force_authenticate(user=self.admin)
        response = self.create_scholarship()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(response.data['is_published'])
        self.assertNotIn('source_url', response.data)
        self.assertEqual(len(response.data['source_records']), 1)
        self.assertEqual(
            response.data['source_records'][0]['verification_status'],
            'NEEDS_REVIEW',
        )
        self.assertTrue(
            Scholarship.objects.filter(
                pk=response.data['id'],
                is_published=False,
            ).exists()
        )

        missing_source = self.client.post(
            '/api/v1/scholarships/admin/',
            {'name': 'No Evidence', 'provider': 'Unknown Provider'},
            format='json',
        )
        self.assertEqual(missing_source.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('source_url', missing_source.data['details'])

    def test_source_verification_gates_publish_and_rejection_unpublishes(self):
        self.client.force_authenticate(user=self.admin)
        created = self.create_scholarship()
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        scholarship = Scholarship.objects.get(pk=created.data['id'])
        source_record = OpportunitySourceRecord.objects.get(
            scholarship=scholarship,
        )

        unverified_publish = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/publish/',
            {},
            format='json',
        )
        self.assertEqual(
            unverified_publish.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        verified = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{source_record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)

        published = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/publish/',
            {},
            format='json',
        )
        self.assertEqual(published.status_code, status.HTTP_200_OK)
        self.assertTrue(published.data['is_published'])

        rejected = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/reject/',
            {},
            format='json',
        )
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.assertFalse(rejected.data['is_published'])
        self.assertEqual(rejected.data['status'], 'CLOSED')
        source_record.refresh_from_db()
        self.assertEqual(source_record.verification_status, 'REJECTED')

        archived = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(archived.status_code, status.HTTP_200_OK)
        self.assertEqual(archived.data['status'], 'ARCHIVED')
        self.assertFalse(archived.data['is_published'])
        public_list = self.client.get('/api/v1/scholarships/')
        self.assertNotIn(
            scholarship.slug,
            {item['slug'] for item in public_list.data['results']},
        )

    def test_changed_facts_require_replacement_and_reverification(self):
        self.client.force_authenticate(user=self.admin)
        created = self.create_scholarship()
        scholarship = Scholarship.objects.get(pk=created.data['id'])
        record = OpportunitySourceRecord.objects.get(scholarship=scholarship)

        verified = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        published = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/publish/',
            {},
            format='json',
        )
        self.assertEqual(published.status_code, status.HTTP_200_OK)

        changed_deadline = (date.today() + timedelta(days=45)).isoformat()
        updated = self.client.patch(
            f'/api/v1/scholarships/admin/{scholarship.slug}/',
            {
                'name': 'Updated Test Scholarship',
                'application_deadline': changed_deadline,
            },
            format='json',
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertFalse(updated.data['is_published'])
        record.refresh_from_db()
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertIsNone(record.verified_at)
        self.assertIsNone(record.verified_by)
        self.assertEqual(
            self.client.get('/api/v1/scholarships/').data['count'],
            0,
        )

        stale_verification = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(
            stale_verification.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        replaced = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/replace-evidence/',
            {'source_url': 'https://provider.example.org/updated-award/'},
            format='json',
        )
        self.assertEqual(replaced.status_code, status.HTTP_200_OK)
        self.assertFalse(replaced.data['is_published'])
        record.refresh_from_db()
        self.assertEqual(
            record.official_source_url,
            'https://provider.example.org/updated-award',
        )
        self.assertEqual(record.normalized_deadline.isoformat(), changed_deadline)
        self.assertEqual(record.source_title, 'Updated Test Scholarship')
        self.assertEqual(record.verification_status, 'NEEDS_REVIEW')
        self.assertIsNone(record.verified_by)
        self.assertTrue(
            record.source_payload['scholarship_facts']['application_deadline']
            == changed_deadline
        )
        audit_event = SecurityAuditEvent.objects.get(
            action='ADMIN_SCHOLARSHIP_EVIDENCE_REPLACED',
            actor=self.admin,
        )
        self.assertEqual(audit_event.details['object_id'], str(scholarship.pk))
        self.assertEqual(
            audit_event.details['before']['official_source_url'],
            'https://provider.example.org/award',
        )
        self.assertEqual(
            audit_event.details['after']['official_source_url'],
            'https://provider.example.org/updated-award',
        )

        reverified = self.client.post(
            f'/api/v1/opportunities/admin/source-records/{record.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(reverified.status_code, status.HTTP_200_OK)
        republished = self.client.post(
            f'/api/v1/scholarships/admin/{scholarship.slug}/publish/',
            {},
            format='json',
        )
        self.assertEqual(republished.status_code, status.HTTP_200_OK)
        public_records = self.client.get('/api/v1/scholarships/')
        self.assertIn(
            scholarship.slug,
            {item['slug'] for item in public_records.data['results']},
        )

    def test_evidence_replacement_is_admin_only(self):
        self.client.force_authenticate(user=self.admin)
        created = self.create_scholarship()
        slug = created.data['slug']

        self.client.force_authenticate(user=self.student)
        forbidden = self.client.post(
            f'/api/v1/scholarships/admin/{slug}/replace-evidence/',
            {'source_url': 'https://provider.example.org/new-award/'},
            format='json',
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=None)
        unauthorized = self.client.post(
            f'/api/v1/scholarships/admin/{slug}/replace-evidence/',
            {'source_url': 'https://provider.example.org/new-award/'},
            format='json',
        )
        self.assertEqual(unauthorized.status_code, status.HTTP_401_UNAUTHORIZED)
