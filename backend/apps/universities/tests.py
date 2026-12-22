from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from .models import University


class UniversityPublicApiTests(APITestCase):
    def test_public_detail_excludes_private_contact_and_internal_statistics(self):
        university = University.objects.create(
            name='Public University',
            description='Public university description',
            country='Ethiopia',
            city='Addis Ababa',
            type='PUBLIC',
            website_url='https://example.com',
            admissions_email='private@example.com',
            phone_number='+251900000000',
        )

        response = self.client.get(f'/api/v1/universities/{university.slug}/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('website_url', response.data)
        self.assertIn('address', response.data)
        self.assertNotIn('admissions_email', response.data)
        self.assertNotIn('phone_number', response.data)
        self.assertNotIn('view_count', response.data)
        self.assertNotIn('application_count', response.data)

    def test_public_list_excludes_view_count(self):
        university = University.objects.create(
            name='Listed University',
            description='Public university description',
            country='Ethiopia',
            city='Addis Ababa',
            type='PUBLIC',
            website_url='https://example.com',
        )

        response = self.client.get('/api/v1/universities/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['slug'], university.slug)
        self.assertNotIn('view_count', response.data['results'][0])


class UniversityAdminApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='university-admin@example.com',
            password='Strong-Test-Password-123!',
            role='ADMIN',
            is_staff=True,
        )
        self.student = User.objects.create_user(
            email='university-student@example.com',
            password='Strong-Test-Password-123!',
        )

    def test_admin_can_create_update_archive_and_restore_without_deleting(self):
        payload = {
            'name': 'Managed University',
            'description': 'A test university.',
            'country': 'Ethiopia',
            'city': 'Addis Ababa',
            'type': 'PUBLIC',
            'website_url': 'https://university.example.org/',
        }

        self.client.force_authenticate(user=self.student)
        denied = self.client.post(
            '/api/v1/universities/admin/',
            payload,
            format='json',
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        created = self.client.post(
            '/api/v1/universities/admin/',
            payload,
            format='json',
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        slug = created.data['slug']

        updated = self.client.patch(
            f'/api/v1/universities/admin/{slug}/',
            {'is_partner': True},
            format='json',
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertTrue(updated.data['is_partner'])

        archived = self.client.post(
            f'/api/v1/universities/admin/{slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(archived.status_code, status.HTTP_200_OK)
        self.assertFalse(archived.data['is_active'])
        self.assertEqual(
            self.client.get(f'/api/v1/universities/{slug}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertTrue(University.objects.filter(slug=slug).exists())

        restored = self.client.post(
            f'/api/v1/universities/admin/{slug}/restore/',
            {},
            format='json',
        )
        self.assertEqual(restored.status_code, status.HTTP_200_OK)
        self.assertTrue(restored.data['is_active'])
