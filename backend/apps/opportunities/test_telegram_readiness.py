import json
import os
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from .telegram_readiness import (
    assert_safe_telegram_readiness_settings,
    telegram_readiness,
)


@override_settings(
    TELEGRAM_WEBHOOK_SECRET='test-webhook-secret',
    TELEGRAM_CHANNEL_USERNAME='@goferscholars',
    TELEGRAM_CHANNEL_ID=-1001234567890,
    TELEGRAM_SEARCH_API_KEY='test-brave-key',
)
class TelegramReadinessTests(SimpleTestCase):
    webhook_url = 'https://gofer.example/api/v1/integrations/telegram/webhook/'

    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                'TELEGRAM_BOT_TOKEN': 'test-private-bot-token',
                'TELEGRAM_WEBHOOK_URL': self.webhook_url,
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    @staticmethod
    def telegram_response(result):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        response.read.return_value = json.dumps({
            'ok': True,
            'result': result,
        }).encode('utf-8')
        return response

    def test_read_only_api_checks_confirm_bot_channel_admin_and_webhook(self):
        responses = {
            'getMe': {
                'id': 42,
                'is_bot': True,
                'username': 'goferexam_bot',
            },
            'getWebhookInfo': {
                'url': self.webhook_url,
                'allowed_updates': ['channel_post', 'edited_channel_post'],
            },
            'getChat': {
                'id': -1001234567890,
                'type': 'channel',
                'username': 'goferscholars',
            },
            'getChatMember': {
                'status': 'administrator',
                'user': {'id': 42, 'is_bot': True},
            },
        }

        def fake_urlopen(request, timeout):
            method = request.full_url.rsplit('/', 1)[-1]
            return self.telegram_response(responses[method])

        with patch(
            'apps.opportunities.telegram_readiness.urlopen',
            side_effect=fake_urlopen,
        ):
            checks = telegram_readiness()

        self.assertTrue(checks['ready'])
        self.assertTrue(checks['channel_identity_confirmed'])
        self.assertTrue(checks['bot_is_channel_admin'])
        self.assertTrue(checks['webhook_matches_configured_url'])
        self.assertTrue(checks['channel_post_updates_enabled'])

    @override_settings(DATABASES={
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': ':memory:',
        },
    })
    def test_readiness_command_does_not_expose_credentials(self):
        output = StringIO()
        responses = {
            'getMe': {
                'id': 42,
                'is_bot': True,
                'username': 'goferexam_bot',
            },
            'getWebhookInfo': {
                'url': self.webhook_url,
                'allowed_updates': ['channel_post', 'edited_channel_post'],
            },
            'getChat': {
                'id': -1001234567890,
                'type': 'channel',
                'username': 'goferscholars',
            },
            'getChatMember': {
                'status': 'administrator',
                'user': {'id': 42, 'is_bot': True},
            },
        }

        def fake_urlopen(request, timeout):
            method = request.full_url.rsplit('/', 1)[-1]
            return self.telegram_response(responses[method])

        with patch(
            'apps.opportunities.telegram_readiness.urlopen',
            side_effect=fake_urlopen,
        ), patch.dict(
            os.environ,
            {'DJANGO_SETTINGS_MODULE': 'config.settings.integration'},
        ):
            call_command('telegram_integration_readiness', stdout=output)

        self.assertIn('Settings module: isolated integration settings', output.getvalue())
        self.assertIn('Database: in-memory SQLite', output.getvalue())
        self.assertIn('Overall readiness: ready', output.getvalue())
        self.assertNotIn('test-private-bot-token', output.getvalue())
        self.assertNotIn('test-webhook-secret', output.getvalue())
        self.assertNotIn('test-brave-key', output.getvalue())
        self.assertNotIn(self.webhook_url, output.getvalue())

    def test_command_refuses_non_integration_settings_before_network_access(self):
        output = StringIO()
        with patch.dict(
            os.environ,
            {'DJANGO_SETTINGS_MODULE': 'config.settings.test'},
        ), patch(
            'apps.opportunities.telegram_readiness.urlopen'
        ) as mocked_urlopen:
            with self.assertRaisesMessage(
                CommandError,
                'Run Telegram readiness with config.settings.integration.',
            ):
                call_command('telegram_integration_readiness', stdout=output)

        mocked_urlopen.assert_not_called()
        self.assertEqual(output.getvalue(), '')

    @override_settings(DATABASES={
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': 'not-in-memory.sqlite3',
        },
    })
    def test_safety_guard_rejects_non_ephemeral_database(self):
        with patch.dict(
            os.environ,
            {'DJANGO_SETTINGS_MODULE': 'config.settings.integration'},
        ):
            with self.assertRaisesMessage(
                ImproperlyConfigured,
                'Telegram readiness requires a single in-memory SQLite database.',
            ):
                assert_safe_telegram_readiness_settings()

    def test_unavailable_bot_api_is_reported_without_error_details(self):
        with patch(
            'apps.opportunities.telegram_readiness.urlopen',
            side_effect=OSError('private transport details'),
        ):
            checks = telegram_readiness()

        self.assertFalse(checks['ready'])
        self.assertFalse(checks['telegram_api_available'])
        self.assertNotIn('private transport details', repr(checks))

    def test_missing_token_skips_all_external_requests(self):
        with patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': ''}), patch(
            'apps.opportunities.telegram_readiness.urlopen'
        ) as mocked_urlopen:
            checks = telegram_readiness()

        self.assertFalse(checks['bot_token_configured'])
        self.assertIsNone(checks['telegram_api_available'])
        mocked_urlopen.assert_not_called()

    @override_settings(TELEGRAM_CHANNEL_ID=9223372036854775808)
    def test_out_of_range_channel_id_is_not_ready_without_network_access(self):
        with patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': ''}), patch(
            'apps.opportunities.telegram_readiness.urlopen'
        ) as mocked_urlopen:
            checks = telegram_readiness()

        self.assertFalse(checks['channel_id_configured'])
        self.assertFalse(checks['ready'])
        mocked_urlopen.assert_not_called()

    def test_non_admin_and_incomplete_update_registration_fail_readiness(self):
        responses = {
            'getMe': {
                'id': 42,
                'is_bot': True,
                'username': 'goferexam_bot',
            },
            'getWebhookInfo': {
                'url': self.webhook_url,
                'allowed_updates': ['channel_post'],
            },
            'getChat': {
                'id': -1001234567890,
                'type': 'channel',
                'username': 'goferscholars',
            },
            'getChatMember': {
                'status': 'member',
                'user': {'id': 42, 'is_bot': True},
            },
        }

        def fake_urlopen(request, timeout):
            method = request.full_url.rsplit('/', 1)[-1]
            return self.telegram_response(responses[method])

        with patch(
            'apps.opportunities.telegram_readiness.urlopen',
            side_effect=fake_urlopen,
        ):
            checks = telegram_readiness()

        self.assertFalse(checks['ready'])
        self.assertFalse(checks['bot_is_channel_admin'])
        self.assertFalse(checks['channel_post_updates_enabled'])
