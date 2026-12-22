from django.test import TestCase

# Create your tests here.
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.applications.models import Application
from apps.consultations.models import Consultation
from apps.documents.models import Document


class DocumentApiWorkflowTests(APITestCase):
    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_directory.cleanup)

        self.student = User.objects.create_user(
            email='document-student@example.com',
            password='SecurePassword123!',
            role='STUDENT',
        )
        self.other_student = User.objects.create_user(
            email='other-document-student@example.com',
            password='SecurePassword123!',
            role='STUDENT',
        )
        self.consultant = User.objects.create_user(
            email='document-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.other_consultant = User.objects.create_user(
            email='other-document-consultant@example.com',
            password='SecurePassword123!',
            role='CONSULTANT',
        )
        self.admin = User.objects.create_user(
            email='document-admin@example.com',
            password='SecurePassword123!',
            role='ADMIN',
        )
        self.application = Application.objects.create(
            student=self.student,
            application_type='UNIVERSITY',
        )

    def upload_document(self, *, application=None, title='Academic transcript'):
        data = {
            'document_type': 'TRANSCRIPT',
            'title': title,
            'file': SimpleUploadedFile(
                'transcript.pdf',
                b'%PDF-1.4 test document',
                content_type='application/pdf',
            ),
        }
        if application:
            data['application'] = str(application.pk)

        return self.client.post(
            '/api/v1/documents/',
            data,
            format='multipart',
        )

    def test_student_upload_admin_assignment_and_consultant_document_review(self):
        self.client.force_authenticate(user=self.student)
        uploaded = self.upload_document(application=self.application)

        self.assertEqual(uploaded.status_code, status.HTTP_201_CREATED)
        document = Document.objects.get(pk=uploaded.data['id'])
        self.assertEqual(document.user, self.student)
        self.assertEqual(document.application, self.application)
        self.client.force_authenticate(user=self.student)
        profile_document = self.upload_document(title='Profile transcript')
        self.assertEqual(profile_document.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(Document.objects.get(pk=profile_document.data['id']).application)

        self.client.force_authenticate(user=self.admin)
        assigned = self.client.patch(
            f'/api/v1/applications/admin/applications/{self.application.pk}/',
            {'consultant': str(self.consultant.pk)},
            format='json',
        )
        self.assertEqual(assigned.status_code, status.HTTP_200_OK)

        reviewed = self.client.post(
            f'/api/v1/documents/{document.pk}/verify/',
            {'status': 'APPROVED', 'verification_notes': 'Verified for the application.'},
            format='json',
        )
        self.assertEqual(reviewed.status_code, status.HTTP_200_OK)
        document.refresh_from_db()
        self.assertEqual(document.status, 'APPROVED')
        self.assertEqual(document.verified_by, self.admin)

        self.client.force_authenticate(user=self.consultant)
        assignments = self.client.get('/api/v1/applications/consultant/assigned/')
        self.assertEqual(assignments.status_code, status.HTTP_200_OK)
        self.assertEqual(
            assignments.data['results'][0]['id'],
            str(self.application.pk),
        )

        documents = self.client.get(
            '/api/v1/documents/by_application/',
            {'application_id': str(self.application.pk)},
        )
        self.assertEqual(documents.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id'] for item in documents.data},
            {str(document.pk), profile_document.data['id']},
        )
        self.assertNotIn('owner_email', documents.data[0])

        download = self.client.get(f'/api/v1/documents/{document.pk}/download/')
        self.assertEqual(download.status_code, status.HTTP_200_OK)
        self.assertEqual(b''.join(download.streaming_content), b'%PDF-1.4 test document')

    def test_consultant_access_through_consultation_uses_consultant_assignment(self):
        document = Document.objects.create(
            user=self.student,
            document_type='TRANSCRIPT',
            title='Consultation transcript',
            file=SimpleUploadedFile('consultation.pdf', b'consultation file'),
        )
        Consultation.objects.create(
            student=self.student,
            consultant=self.consultant,
            title='Application guidance',
            scheduled_date='2030-01-01',
            scheduled_time='10:00',
        )

        self.client.force_authenticate(user=self.consultant)
        response = self.client.get('/api/v1/documents/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], str(document.pk))

    def test_unassigned_consultant_cannot_list_or_download_student_documents(self):
        self.client.force_authenticate(user=self.student)
        uploaded = self.upload_document(application=self.application)
        document_id = uploaded.data['id']

        self.client.force_authenticate(user=self.other_consultant)
        documents = self.client.get(
            '/api/v1/documents/by_application/',
            {'application_id': str(self.application.pk)},
        )
        download = self.client.get(f'/api/v1/documents/{document_id}/download/')

        self.assertEqual(documents.status_code, status.HTTP_200_OK)
        self.assertEqual(documents.data, [])
        self.assertEqual(download.status_code, status.HTTP_403_FORBIDDEN)
