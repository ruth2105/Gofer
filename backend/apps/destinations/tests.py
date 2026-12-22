from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from .models import Destination


class DestinationPublicApiTests(APITestCase):
    def test_public_detail_excludes_internal_statistics(self):
        destination = Destination.objects.create(
            name='Test Destination',
            description='Public destination description',
            primary_language='English',
        )

        response = self.client.get(f'/api/v1/destinations/{destination.slug}/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('highlights', response.data)
        self.assertIn('official_education_website', response.data)
        self.assertNotIn('view_count', response.data)
        self.assertNotIn('scholarship_count', response.data)
        self.assertNotIn('created_at', response.data)
        self.assertNotIn('updated_at', response.data)

    def test_public_list_excludes_view_count(self):
        destination = Destination.objects.create(
            name='Listed Destination',
            description='Public destination description',
            primary_language='English',
        )

        response = self.client.get('/api/v1/destinations/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['slug'], destination.slug)
        self.assertNotIn('view_count', response.data['results'][0])


class DestinationAdminApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='destination-admin@example.com',
            password='Strong-Test-Password-123!',
            role='ADMIN',
            is_staff=True,
        )
        self.client.force_authenticate(user=self.admin)

    def test_admin_can_create_archive_and_restore_destination(self):
        payload = {
            'name': 'Managed Destination',
            'description': 'A test destination.',
            'primary_language': 'English',
        }
        created = self.client.post(
            '/api/v1/destinations/admin/',
            payload,
            format='json',
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        slug = created.data['slug']

        archived = self.client.post(
            f'/api/v1/destinations/admin/{slug}/archive/',
            {},
            format='json',
        )
        self.assertEqual(archived.status_code, status.HTTP_200_OK)
        self.assertFalse(archived.data['is_active'])
        self.assertEqual(
            self.client.get(f'/api/v1/destinations/{slug}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertTrue(Destination.objects.filter(slug=slug).exists())

        restored = self.client.post(
            f'/api/v1/destinations/admin/{slug}/restore/',
            {},
            format='json',
        )
        self.assertEqual(restored.status_code, status.HTTP_200_OK)
        self.assertTrue(restored.data['is_active'])

    def test_slug_conflicts_are_disambiguated(self):
        first = Destination.objects.create(
            name='North Region',
            description='First.',
            primary_language='English',
        )
        second = Destination.objects.create(
            name='North-Region',
            description='Second.',
            primary_language='English',
        )
        self.assertNotEqual(first.slug, second.slug)
