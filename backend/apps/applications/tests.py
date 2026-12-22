from datetime import date

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import SecurityAuditEvent, User
from apps.opportunities.models import Opportunity
from apps.notifications.models import Notification
from apps.opportunities.models import (
    CollectionRun,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.scholarships.models import Scholarship
from apps.universities.models import University
from .models import Application, SavedOpportunity


class ApplicationApiTests(APITestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email='student@example.com',
            password='SecurePassword123!',
            role='STUDENT',
        )
        self.other_student = User.objects.create_user(
            email='other@example.com',
            password='SecurePassword123!',
            role='STUDENT',
        )
        self.university = University.objects.create(
            name='Example University',
            description='A test university.',
            country='Canada',
            city='Toronto',
            type='PUBLIC',
            website_url='https://example.edu',
        )
        self.url = '/api/v1/applications/'
        self.client.force_authenticate(user=self.student)

    def create_application(self, student=None):
        return Application.objects.create(
            student=student or self.student,
            application_type='UNIVERSITY',
            university=self.university,
        )

    def create_public_opportunity(self, **overrides):
        data = {
            'title': 'Research Internship',
            'description': 'A verified research internship.',
            'organization': 'Example Institute',
            'category': 'INTERNSHIP',
            'application_deadline': date(2027, 1, 1),
            'application_url': 'https://example.org/apply/',
            **overrides,
        }
        opportunity = Opportunity.objects.create(**data)
        reviewer = User.objects.create_user(
            email=f'opportunity-reviewer-{opportunity.pk}@example.com',
            password='SecurePassword123!',
            role='ADMIN',
        )
        source = OpportunitySource.objects.create(
            name=f'Official opportunity source {opportunity.pk}',
            organization=opportunity.organization,
            base_url=f'https://{opportunity.pk}.example.org/',
            source_type='OFFICIAL_PROVIDER',
            collection_method='API',
            is_active=True,
        )
        run = CollectionRun.objects.create(source=source)
        OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            opportunity=opportunity,
            source_record_key=f'opportunity-{opportunity.pk}',
            official_source_url=f'https://{opportunity.pk}.example.org/listing/',
            official_application_url=opportunity.application_url,
            source_title=opportunity.title,
            normalized_title=opportunity.title.lower(),
            normalized_organization=opportunity.organization.lower(),
            normalized_deadline=opportunity.application_deadline,
            eligibility_scope=opportunity.eligibility_scope,
            eligible_nationalities=opportunity.eligible_nationalities,
            excluded_nationalities=opportunity.excluded_nationalities,
            source_payload={'title': opportunity.title},
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
            verification_status='VERIFIED',
            verified_at=timezone.now(),
            verified_by=reviewer,
        )
        opportunity.is_published = True
        opportunity.save()
        return opportunity

    def test_students_can_create_and_list_only_their_own_drafts(self):
        response = self.client.post(self.url, {
            'application_type': 'UNIVERSITY',
            'university': str(self.university.id),
            'program_name': 'Computer Science',
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        application = Application.objects.get(id=response.data['id'])
        self.assertEqual(application.student, self.student)
        self.assertEqual(application.status, 'DRAFT')
        self.assertEqual(response.data['university_name'], self.university.name)

        self.create_application(student=self.other_student)
        list_response = self.client.get(self.url)

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data['count'], 1)
        self.assertEqual(list_response.data['results'][0]['id'], str(application.id))

    def test_student_cannot_retrieve_another_students_application(self):
        application = self.create_application(student=self.other_student)

        response = self.client.get(f'{self.url}{application.id}/')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_students_cannot_set_managed_fields(self):
        response = self.client.post(self.url, {
            'application_type': 'UNIVERSITY',
            'university': str(self.university.id),
            'status': 'ACCEPTED',
            'admin_notes': 'Attempt to set internal notes',
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Application.objects.exists())

    def test_students_cannot_set_application_ownership(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )

        response = self.client.post(self.url, {
            'application_type': 'UNIVERSITY',
            'university': str(self.university.id),
            'student': str(self.other_student.id),
            'consultant': str(consultant.id),
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('student', response.data['details'])
        self.assertIn('consultant', response.data['details'])
        self.assertFalse(Application.objects.exists())

    def test_students_cannot_change_application_ownership(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        application = self.create_application()

        response = self.client.patch(
            f'{self.url}{application.id}/',
            {
                'student': str(self.other_student.id),
                'consultant': str(consultant.id),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        application.refresh_from_db()
        self.assertEqual(application.student, self.student)
        self.assertIsNone(application.consultant)

    def test_application_requires_one_target_matching_its_type(self):
        response = self.client.post(self.url, {
            'application_type': 'UNIVERSITY',
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('university', response.data['details'])

    def test_student_can_create_a_scholarship_draft_from_the_published_catalogue(self):
        scholarship = Scholarship.objects.create(
            name='Published Scholarship',
            description='A published test scholarship.',
            provider='Example Foundation',
            country='Canada',
            type='FULL',
            level='GRADUATE',
            amount='1000.00',
            application_deadline=date(2027, 1, 1),
            application_url='https://example.org/apply/',
            is_published=False,
        )
        reviewer = User.objects.create_user(
            email='scholarship-reviewer@example.com',
            password='SecurePassword123!',
            role='ADMIN',
        )
        source = OpportunitySource.objects.create(
            name='Official scholarship source',
            organization='Example Foundation',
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
            source_record_key='published-scholarship',
            official_source_url='https://example.org/scholarships/published/',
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
            verified_by=reviewer,
        )
        scholarship.is_published = True
        scholarship.save()

        response = self.client.post(self.url, {
            'application_type': 'SCHOLARSHIP',
            'scholarship': str(scholarship.id),
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['scholarship_name'], scholarship.name)
        self.assertEqual(response.data['status'], 'DRAFT')

    def test_scholarship_application_requires_a_published_scholarship(self):
        scholarship = Scholarship.objects.create(
            name='Example Scholarship',
            description='A test scholarship.',
            provider='Example Foundation',
            country='Canada',
            type='FULL',
            level='GRADUATE',
            amount='1000.00',
            application_deadline=date(2027, 1, 1),
            is_published=False,
        )

        response = self.client.post(self.url, {
            'application_type': 'SCHOLARSHIP',
            'scholarship': str(scholarship.id),
        })

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Application.objects.exists())

    def test_student_can_mark_draft_submitted_then_withdraw(self):
        application = self.create_application()

        submit_response = self.client.post(f'{self.url}{application.id}/submit/')

        self.assertEqual(submit_response.status_code, status.HTTP_200_OK)
        self.assertEqual(submit_response.data['status'], 'SUBMITTED')
        self.assertIsNotNone(submit_response.data['submission_date'])
        self.assertEqual(len(submit_response.data['status_updates']), 1)

        withdraw_response = self.client.post(f'{self.url}{application.id}/withdraw/')

        self.assertEqual(withdraw_response.status_code, status.HTTP_200_OK)
        self.assertEqual(withdraw_response.data['status'], 'WITHDRAWN')
        self.assertEqual(len(withdraw_response.data['status_updates']), 2)

    def test_submitted_application_cannot_be_edited_or_submitted_again(self):
        application = self.create_application()
        application.add_status_update('SUBMITTED', 'Submitted for test.')

        update_response = self.client.patch(
            f'{self.url}{application.id}/',
            {'notes': 'Changed after submission'},
        )
        submit_response = self.client.post(f'{self.url}{application.id}/submit/')

        self.assertEqual(update_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(submit_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_student_can_edit_their_own_draft(self):
        application = self.create_application()

        response = self.client.patch(
            f'{self.url}{application.id}/',
            {'notes': 'Prepare the translated transcript.'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['notes'], 'Prepare the translated transcript.')
        self.assertEqual(response.data['status'], 'DRAFT')

    def test_non_students_cannot_use_application_tracker(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.client.force_authenticate(user=consultant)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_consultant_sees_only_applications_assigned_to_them(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        other_consultant = User.objects.create_user(
            email='other-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        assigned = self.create_application()
        assigned.consultant = consultant
        assigned.save(update_fields=['consultant'])
        other_assigned = self.create_application(student=self.other_student)
        other_assigned.consultant = other_consultant
        other_assigned.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        response = self.client.get('/api/v1/applications/consultant/assigned/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(assigned.id))
        self.assertEqual(response.data['results'][0]['student_email'], self.student.email)
        self.assertNotIn('notes', response.data['results'][0])
        self.assertNotIn('admin_notes', response.data['results'][0])

    def test_consultant_list_excludes_unassigned_applications(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        unassigned = self.create_application()
        self.client.force_authenticate(user=consultant)

        response = self.client.get('/api/v1/applications/consultant/assigned/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertNotIn(str(unassigned.id), str(response.data))

    def test_consultant_can_filter_assigned_applications_by_status(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        other_consultant = User.objects.create_user(
            email='other-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        draft = self.create_application()
        draft.consultant = consultant
        draft.save(update_fields=['consultant'])
        submitted = self.create_application(student=self.other_student)
        submitted.consultant = consultant
        submitted.status = 'SUBMITTED'
        submitted.save(update_fields=['consultant', 'status'])
        other_submitted = self.create_application()
        other_submitted.consultant = other_consultant
        other_submitted.status = 'SUBMITTED'
        other_submitted.save(update_fields=['consultant', 'status'])
        self.client.force_authenticate(user=consultant)

        response = self.client.get(
            '/api/v1/applications/consultant/assigned/',
            {'status': 'SUBMITTED'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(submitted.id))
        self.assertNotIn(str(other_submitted.id), str(response.data))

    def test_consultant_status_filter_rejects_unknown_status(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.client.force_authenticate(user=consultant)

        response = self.client.get(
            '/api/v1/applications/consultant/assigned/',
            {'status': 'NOT_A_STATUS'},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('status', response.data['details'])

    def test_consultant_search_remains_scoped_to_assigned_applications(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        other_consultant = User.objects.create_user(
            email='other-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        assigned = self.create_application()
        assigned.consultant = consultant
        assigned.save(update_fields=['consultant'])
        unassigned_match = self.create_application(student=self.other_student)
        unassigned_match.consultant = other_consultant
        unassigned_match.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        response = self.client.get(
            '/api/v1/applications/consultant/assigned/',
            {'search': self.other_student.email},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertNotIn(str(unassigned_match.id), str(response.data))
        self.assertNotIn(str(assigned.id), str(response.data))

    def test_consultant_search_finds_assigned_student_by_name_and_email(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.student.first_name = 'Maya'
        self.student.last_name = 'Student'
        self.student.save(update_fields=['first_name', 'last_name'])
        assigned = self.create_application()
        assigned.consultant = consultant
        assigned.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        for search_term in ('Maya', self.student.email):
            with self.subTest(search=search_term):
                response = self.client.get(
                    '/api/v1/applications/consultant/assigned/',
                    {'search': search_term},
                )

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data['count'], 1)
                self.assertEqual(response.data['results'][0]['id'], str(assigned.id))

    def test_student_can_save_track_and_remove_a_public_opportunity(self):
        opportunity = self.create_public_opportunity()
        url = '/api/v1/applications/saved-opportunities/'

        created = self.client.post(url, {'opportunity': str(opportunity.id)})

        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        saved = SavedOpportunity.objects.get(student=self.student, opportunity=opportunity)
        self.assertEqual(created.data['status'], 'SAVED')
        self.assertEqual(
            created.data['opportunity_details']['application_deadline'],
            '2027-01-01',
        )

        updated = self.client.patch(
            f'{url}{saved.id}/',
            {'status': 'APPLIED', 'notes': 'Submitted through the provider portal.'},
        )
        saved.refresh_from_db()

        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(saved.status, 'APPLIED')
        self.assertIsNotNone(saved.applied_at)
        self.assertEqual(saved.notes, 'Submitted through the provider portal.')

        removed = self.client.delete(f'{url}{saved.id}/')
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(SavedOpportunity.objects.filter(pk=saved.pk).exists())

    def test_students_cannot_save_unpublished_opportunities(self):
        opportunity = Opportunity.objects.create(
            title='Unpublished research internship',
            description='Not available to students.',
            organization='Example Institute',
            category='INTERNSHIP',
            application_url='https://example.org/private/',
        )

        response = self.client.post(
            '/api/v1/applications/saved-opportunities/',
            {'opportunity': str(opportunity.id)},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(SavedOpportunity.objects.exists())

    def test_students_can_only_list_and_retrieve_their_own_saved_opportunities(self):
        opportunity = self.create_public_opportunity()
        other_saved = SavedOpportunity.objects.create(
            student=self.other_student,
            opportunity=opportunity,
        )
        url = '/api/v1/applications/saved-opportunities/'

        list_response = self.client.get(url)
        detail_response = self.client.get(f'{url}{other_saved.id}/')

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data['count'], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_consultant_pagination_preserves_assignment_scope(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        other_consultant = User.objects.create_user(
            email='other-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        assigned_ids = []
        for _ in range(21):
            application = self.create_application()
            application.consultant = consultant
            application.save(update_fields=['consultant'])
            assigned_ids.append(str(application.id))

        other_application = self.create_application(student=self.other_student)
        other_application.consultant = other_consultant
        other_application.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        response = self.client.get(
            '/api/v1/applications/consultant/assigned/',
            {'page': 2},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 21)
        self.assertEqual(len(response.data['results']), 1)
        self.assertIn(response.data['results'][0]['id'], assigned_ids)
        self.assertNotIn(str(other_application.id), assigned_ids)
        self.assertNotIn(str(other_application.id), str(response.data))

    def test_invalid_ordering_does_not_expand_assigned_results(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        other_consultant = User.objects.create_user(
            email='other-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        assigned = self.create_application()
        assigned.consultant = consultant
        assigned.save(update_fields=['consultant'])
        other_application = self.create_application(student=self.other_student)
        other_application.consultant = other_consultant
        other_application.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        response = self.client.get(
            '/api/v1/applications/consultant/assigned/',
            {'ordering': 'student__email'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(assigned.id))
        self.assertNotIn(str(other_application.id), str(response.data))

    def test_consultant_cannot_retrieve_application_assigned_to_another_consultant(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        other_consultant = User.objects.create_user(
            email='other-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        application = self.create_application()
        application.consultant = other_consultant
        application.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        response = self.client.get(f'{self.url}{application.id}/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_consultant_cannot_retrieve_unassigned_application(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        application = self.create_application()
        self.client.force_authenticate(user=consultant)

        response = self.client.get(f'{self.url}{application.id}/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_consultant_cannot_access_another_consultants_application(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        assigned = self.create_application()
        self.client.force_authenticate(user=consultant)

        response = self.client.get('/api/v1/applications/consultant/assigned/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertNotIn(str(assigned.id), str(response.data))

    def test_students_cannot_access_consultant_application_list(self):
        response = self.client.get('/api/v1/applications/consultant/assigned/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_overview_requires_an_administrator(self):
        response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_consultant_cannot_access_admin_overview(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.client.force_authenticate(user=consultant)

        response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_consultant_and_admin_endpoints_require_authentication(self):
        self.client.force_authenticate(user=None)

        consultant_response = self.client.get(
            '/api/v1/applications/consultant/assigned/'
        )
        admin_response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(consultant_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(admin_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_admin_can_view_aggregate_overview_without_student_records(self):
        administrator = User.objects.create_user(
            email='admin@example.com',
            password='SecurePassword123!',
            role='ADMIN',
        )
        self.create_application()
        self.client.force_authenticate(user=administrator)

        response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['users']['students'], 2)
        self.assertEqual(response.data['users']['administrators'], 1)
        self.assertEqual(response.data['catalogues']['universities'], 1)
        self.assertEqual(response.data['opportunities'], {
            'published': 0,
            'pending_review': 0,
            'active_sources': 0,
        })
        self.assertEqual(response.data['applications']['total'], 1)
        self.assertEqual(response.data['applications']['by_status'], {'DRAFT': 1})
        self.assertNotIn('results', response.data)
        self.assertNotIn('email', response.data)

    def test_admin_overview_counts_verified_public_opportunities(self):
        administrator = User.objects.create_user(
            email='opportunity-admin@example.com',
            password='SecurePassword123!',
            role='ADMIN',
        )
        self.create_public_opportunity()
        self.client.force_authenticate(user=administrator)

        response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['opportunities'], {
            'published': 1,
            'pending_review': 0,
            'active_sources': 1,
        })

    def test_superadmin_can_view_admin_overview(self):
        superadmin = User.objects.create_user(
            email='superadmin@example.com',
            password='SecurePassword123!',
            role='SUPERADMIN',
        )
        self.client.force_authenticate(user=superadmin)

        response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['users']['administrators'], 1)

    def test_admin_overview_returns_zero_counts_for_empty_workflows(self):
        administrator = User.objects.create_user(
            email='admin@example.com',
            password='SecurePassword123!',
            role='ADMIN',
        )
        self.client.force_authenticate(user=administrator)

        response = self.client.get('/api/v1/applications/admin/overview/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['applications'], {
            'total': 0,
            'by_status': {},
        })
        self.assertEqual(response.data['consultations'], {
            'total': 0,
            'by_status': {},
        })
        self.assertEqual(response.data['opportunities'], {
            'published': 0,
            'pending_review': 0,
            'active_sources': 0,
        })

    def test_assigned_consultant_can_start_review_of_submitted_application(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        application = self.create_application()
        application.consultant = consultant
        application.status = 'SUBMITTED'
        application.save(update_fields=['consultant', 'status'])
        self.client.force_authenticate(user=consultant)

        response = self.client.post(
            f'/api/v1/applications/consultant/assigned/{application.id}/start-review/',
            {'note': 'Checking the supporting documents.'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'UNDER_REVIEW')
        application.refresh_from_db()
        self.assertEqual(application.status, 'UNDER_REVIEW')
        self.assertEqual(
            application.status_updates[-1]['note'],
            'Checking the supporting documents.',
        )
        notification = Notification.objects.get(user=self.student)
        self.assertEqual(notification.title, 'Application review started')

    def test_consultant_cannot_start_review_for_unassigned_application(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        application = self.create_application()
        application.status = 'SUBMITTED'
        application.save(update_fields=['status'])
        self.client.force_authenticate(user=consultant)

        response = self.client.post(
            f'/api/v1/applications/consultant/assigned/{application.id}/start-review/',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        application.refresh_from_db()
        self.assertEqual(application.status, 'SUBMITTED')

    def test_consultant_cannot_start_review_before_student_submission(self):
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        application = self.create_application()
        application.consultant = consultant
        application.save(update_fields=['consultant'])
        self.client.force_authenticate(user=consultant)

        response = self.client.post(
            f'/api/v1/applications/consultant/assigned/{application.id}/start-review/',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        application.refresh_from_db()
        self.assertEqual(application.status, 'DRAFT')

    def test_student_cannot_use_consultant_review_action(self):
        application = self.create_application()
        application.status = 'SUBMITTED'
        application.save(update_fields=['status'])

        response = self.client.post(
            f'/api/v1/applications/consultant/assigned/{application.id}/start-review/',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        application.refresh_from_db()
        self.assertEqual(application.status, 'SUBMITTED')


class AdminApplicationApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='admin-applications@example.com',
            password='SecurePassword123!',
            role='ADMIN',
            is_staff=True,
        )
        self.student = User.objects.create_user(
            email='application-student@example.com',
            password='SecurePassword123!',
            role='STUDENT',
        )
        self.consultant = User.objects.create_user(
            email='application-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.university = University.objects.create(
            name='Application University',
            description='A university for application admin tests.',
            country='Canada',
            city='Toronto',
            type='PUBLIC',
            website_url='https://application.example.edu',
        )
        self.application = Application.objects.create(
            student=self.student,
            application_type='UNIVERSITY',
            university=self.university,
            status='SUBMITTED',
        )
        self.url = '/api/v1/applications/admin/applications/'
        self.client.force_authenticate(user=self.admin)

    def test_admin_can_list_applications_and_filter_by_status(self):
        response = self.client.get(self.url, {'status': 'SUBMITTED'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        item = response.data['results'][0]
        self.assertEqual(item['id'], str(self.application.pk))
        self.assertEqual(item['student_email'], self.student.email)
        self.assertEqual(item['university_name'], self.university.name)

    def test_admin_can_assign_consultant_and_update_status_with_audit_and_notifications(self):
        response = self.client.patch(
            f'{self.url}{self.application.pk}/',
            {
                'status': 'UNDER_REVIEW',
                'consultant': str(self.consultant.pk),
                'admin_notes': 'Review supporting documents.',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, 'UNDER_REVIEW')
        self.assertEqual(self.application.consultant, self.consultant)
        self.assertEqual(self.application.admin_notes, 'Review supporting documents.')
        self.assertEqual(
            self.application.status_updates[-1]['note'],
            'Status updated by an administrator.',
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.student,
                title='Application status updated',
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.consultant,
                title='Application assigned',
            ).exists()
        )
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                action='ADMIN_APPLICATION_UPDATED',
                actor=self.admin,
                target=self.student,
            ).exists()
        )

    def test_admin_decision_status_sets_decision_date(self):
        response = self.client.patch(
            f'{self.url}{self.application.pk}/',
            {'status': 'ACCEPTED'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.application.refresh_from_db()
        self.assertEqual(self.application.decision_date, timezone.localdate())
        self.assertEqual(self.application.status_updates[-1]['status'], 'ACCEPTED')

    def test_non_admin_cannot_read_or_update_application_management(self):
        self.client.force_authenticate(user=self.student)

        listed = self.client.get(self.url)
        updated = self.client.patch(
            f'{self.url}{self.application.pk}/',
            {'status': 'ACCEPTED'},
            format='json',
        )

        self.assertEqual(listed.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(updated.status_code, status.HTTP_403_FORBIDDEN)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, 'SUBMITTED')

    def test_admin_cannot_assign_inactive_consultant(self):
        self.consultant.is_active = False
        self.consultant.save(update_fields=['is_active'])

        response = self.client.patch(
            f'{self.url}{self.application.pk}/',
            {'consultant': str(self.consultant.pk)},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.application.refresh_from_db()
        self.assertIsNone(self.application.consultant_id)
