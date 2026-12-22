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
    SMSHUB_API_KEY='sk_live_test-smshub-secret',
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
        self.assertIn('SMSHub API key (format): configured', report)
        self.assertIn(
            'SMSHub account approval, KYC, credits, and recipient authorization: '
            'verify manually before live sends.',
            report,
        )
        self.assertIn(
            'Provider credentials and sender format ready: yes',
            report,
        )
        self.assertIn('No provider requests were made.', report)
        self.assertNotIn('test-brevo-secret', report)
        self.assertNotIn('test-smshub-secret', report)
        self.assertNotIn('sender@example.test', report)

    def test_malformed_api_key_and_incomplete_email_settings_are_not_ready(self):
        with override_settings(
            BREVO_API_KEY='',
            DEFAULT_FROM_EMAIL='not-an-email',
            SMSHUB_API_KEY='invalid-key',
        ):
            readiness = provider_readiness()

        self.assertEqual(
            readiness,
            {
                'brevo_api_key': False,
                'brevo_sender': False,
                'smshub_api_key': False,
            },
        )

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
            SMSHUB_API_KEY='',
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
                confirm_smshub_live_sms_test=True,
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

    def test_server_requires_explicit_live_sms_confirmation(self):
        with patch(
            'apps.common.management.commands.run_provider_integration_server.call_command'
        ) as call:
            with self.assertRaisesMessage(
                CommandError,
                'Confirm SMSHub account approval, credits',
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
