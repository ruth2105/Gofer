import os
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings

from .provider_integration import provider_readiness

INTEGRATION_SETTINGS = 'config.settings.integration'


@override_settings(
    DEBUG=True,
    DATABASES={
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': ':memory:',
        },
    },
    EMAIL_BACKEND='config.email_backends.brevo.BrevoEmailBackend',
    BREVO_API_KEY='test-brevo-secret',
    DEFAULT_FROM_EMAIL='sender@example.test',
    TWILIO_ACCOUNT_SID='AC' + ('a' * 32),
    TWILIO_AUTH_TOKEN='test-twilio-secret',
    TWILIO_FROM_NUMBER='GOFER EXAM',
)
@patch.dict(os.environ, {'DJANGO_SETTINGS_MODULE': INTEGRATION_SETTINGS})
class ProviderIntegrationReadinessTests(SimpleTestCase):
    def test_readiness_command_reports_status_only_and_does_not_send(self):
        output = StringIO()

        call_command('provider_integration_readiness', stdout=output)

        report = output.getvalue()
        self.assertIn('Provider integration safety: PASS', report)
        self.assertIn('Database: in-memory SQLite', report)
        self.assertIn('Brevo API key: configured', report)
        self.assertIn('Twilio auth token: configured', report)
        self.assertIn(
            'Ethiopia-compatible alphanumeric sender format: configured',
            report,
        )
        self.assertIn(
            'Provider credentials and Ethiopia sender format ready: yes',
            report,
        )
        self.assertIn('No provider requests were made.', report)
        self.assertNotIn('test-brevo-secret', report)
        self.assertNotIn('test-twilio-secret', report)
        self.assertNotIn('sender@example.test', report)

    def test_malformed_sender_and_incomplete_credentials_are_not_ready(self):
        with override_settings(
            BREVO_API_KEY='',
            DEFAULT_FROM_EMAIL='not-an-email',
            TWILIO_ACCOUNT_SID='wrong-format',
            TWILIO_AUTH_TOKEN='',
            TWILIO_FROM_NUMBER='0912345678',
        ):
            readiness = provider_readiness()

        self.assertEqual(
            readiness,
            {
                'brevo_api_key': False,
                'brevo_sender': False,
                'twilio_account_sid': False,
                'twilio_auth_token': False,
                'twilio_sender': False,
                'twilio_ethiopia_sender_format': False,
            },
        )

    def test_numeric_sender_is_not_marked_ethiopia_compatible(self):
        with override_settings(TWILIO_FROM_NUMBER='+15005550006'):
            readiness = provider_readiness()

        self.assertTrue(readiness['twilio_sender'])
        self.assertFalse(readiness['twilio_ethiopia_sender_format'])

    def test_readiness_rejects_non_memory_or_multiple_databases(self):
        output = StringIO()
        with override_settings(
            DATABASES={
                'default': {
                    'ENGINE': 'django.db.backends.sqlite3',
                    'NAME': 'not-memory.sqlite3',
                },
                'production': {
                    'ENGINE': 'django.db.backends.postgresql',
                    'NAME': 'not-used',
                },
            }
        ):
            with self.assertRaisesMessage(
                CommandError,
                'single in-memory SQLite database',
            ):
                call_command('provider_integration_readiness', stdout=output)

        self.assertEqual(output.getvalue(), '')

    def test_server_refuses_to_start_until_every_provider_is_configured(self):
        with override_settings(
            BREVO_API_KEY='',
            TWILIO_AUTH_TOKEN='',
        ), patch(
            'apps.common.management.commands.run_provider_integration_server.call_command'
        ) as call:
            with self.assertRaisesMessage(CommandError, 'Provider settings are incomplete'):
                call_command('run_provider_integration_server')

        call.assert_not_called()

    def test_server_migrates_memory_database_then_runs_single_threaded_localhost(self):
        with patch(
            'apps.common.management.commands.run_provider_integration_server.call_command'
        ) as call:
            call_command(
                'run_provider_integration_server',
                confirm_ethiopia_sender_registration=True,
                stdout=StringIO(),
            )

        self.assertEqual(call.call_args_list[0].args, ('migrate',))
        self.assertEqual(
            call.call_args_list[0].kwargs,
            {'interactive': False},
        )
        self.assertEqual(
            call.call_args_list[1].args,
            ('runserver', '127.0.0.1:8000'),
        )
        self.assertEqual(
            call.call_args_list[1].kwargs,
            {'use_reloader': False, 'use_threading': False},
        )

    def test_server_requires_explicit_sender_registration_confirmation(self):
        with patch(
            'apps.common.management.commands.run_provider_integration_server.call_command'
        ) as call:
            with self.assertRaisesMessage(
                CommandError,
                'Confirm in Twilio Console',
            ):
                call_command('run_provider_integration_server')

        call.assert_not_called()


class ProviderIntegrationSettingsGuardTests(SimpleTestCase):
    def test_readiness_refuses_other_settings_modules(self):
        with patch.dict(os.environ, {'DJANGO_SETTINGS_MODULE': 'config.settings.production'}):
            with self.assertRaisesMessage(
                CommandError,
                'Use config.settings.integration',
            ):
                call_command('provider_integration_readiness', stdout=StringIO())
