import os
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from .models import User


class InitialAdminBootstrapCommandTests(TestCase):
    def setUp(self):
        self.email = 'bootstrap.admin@example.org'
        self.password = 'Bootstrap-Only-Password-784!'
        self.env_patch = patch.dict(os.environ, {
            'GOFER_INITIAL_ADMIN_EMAIL': '',
            'GOFER_INITIAL_ADMIN_PASSWORD': '',
        })
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def configure_credentials(self):
        os.environ['GOFER_INITIAL_ADMIN_EMAIL'] = self.email
        os.environ['GOFER_INITIAL_ADMIN_PASSWORD'] = self.password

    def test_missing_credentials_skips_without_creating_a_user(self):
        output = StringIO()

        call_command('bootstrap_initial_admin', stdout=output)

        self.assertEqual(User.objects.count(), 0)
        self.assertIn('skipped', output.getvalue())

    def test_creates_first_superuser_without_logging_password(self):
        self.configure_credentials()
        output = StringIO()

        call_command('bootstrap_initial_admin', stdout=output)

        user = User.objects.get(email=self.email)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertEqual(user.role, 'SUPERADMIN')
        self.assertTrue(user.check_password(self.password))
        self.assertNotIn(self.password, output.getvalue())

    def test_existing_matching_superuser_makes_bootstrap_idempotent(self):
        self.configure_credentials()
        call_command('bootstrap_initial_admin', stdout=StringIO())
        output = StringIO()

        call_command('bootstrap_initial_admin', stdout=output)

        self.assertEqual(User.objects.count(), 1)
        self.assertIn('already exists', output.getvalue())

    def test_creates_admin_without_promoting_existing_student_accounts(self):
        User.objects.create_user(
            email='student@example.org',
            password='Student-Test-Password-123!',
        )
        self.configure_credentials()

        call_command('bootstrap_initial_admin', stdout=StringIO())

        admin = User.objects.get(email=self.email)
        self.assertTrue(admin.is_superuser)
        self.assertEqual(User.objects.count(), 2)

    def test_does_not_promote_an_existing_account_with_the_bootstrap_email(self):
        User.objects.create_user(
            email=self.email,
            password='Student-Test-Password-123!',
        )
        self.configure_credentials()
        errors = StringIO()

        call_command(
            'bootstrap_initial_admin',
            stdout=StringIO(),
            stderr=errors,
        )

        self.assertFalse(User.objects.filter(is_superuser=True).exists())
        self.assertIn('already belongs to an existing account', errors.getvalue())

    def test_skips_partial_or_weak_credentials_without_logging_password(self):
        os.environ['GOFER_INITIAL_ADMIN_EMAIL'] = self.email
        output = StringIO()
        call_command(
            'bootstrap_initial_admin',
            stdout=StringIO(),
            stderr=output,
        )
        self.assertIn('set both', output.getvalue())

        os.environ['GOFER_INITIAL_ADMIN_PASSWORD'] = 'short'
        output = StringIO()
        call_command(
            'bootstrap_initial_admin',
            stdout=StringIO(),
            stderr=output,
        )

        self.assertEqual(User.objects.count(), 0)
        self.assertIn('at least 16 characters', output.getvalue())
        self.assertNotIn('short', output.getvalue())
