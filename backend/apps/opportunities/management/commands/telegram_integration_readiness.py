from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from apps.opportunities.telegram_readiness import (
    assert_safe_telegram_readiness_settings,
    telegram_readiness,
)


class Command(BaseCommand):
    help = 'Check Telegram intake readiness without changing webhook settings.'

    def handle(self, *_args, **_options):
        try:
            assert_safe_telegram_readiness_settings()
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from None

        checks = telegram_readiness()
        self.stdout.write('Telegram integration readiness (read-only)')
        self.stdout.write('Settings module: isolated integration settings')
        self.stdout.write('Database: in-memory SQLite')
        self._write_status('Bot token', checks['bot_token_configured'])
        self._write_status('Webhook secret format', checks['webhook_secret_valid'])
        self._write_status(
            'Configured channel username is @goferscholars',
            checks['channel_username_correct'],
        )
        self._write_status('Numeric channel ID', checks['channel_id_configured'])
        self._write_status('HTTPS webhook URL', checks['webhook_url_valid'])
        self._write_status('Brave Search API key', checks['brave_key_configured'])
        self._write_remote_status(
            'Telegram Bot API reachable',
            checks['telegram_api_available'],
        )
        self._write_remote_status(
            'Bot identity is @goferexam_bot',
            checks['bot_identity_confirmed'],
        )
        self._write_remote_status(
            'Configured channel identity matches',
            checks['channel_identity_confirmed'],
        )
        self._write_remote_status(
            'Bot is a channel administrator',
            checks['bot_is_channel_admin'],
        )
        self._write_remote_status(
            'Webhook registration matches configured URL',
            checks['webhook_matches_configured_url'],
        )
        self._write_remote_status(
            'New and edited channel posts are enabled',
            checks['channel_post_updates_enabled'],
        )
        status = 'ready' if checks['ready'] else 'not ready'
        self.stdout.write(f'Overall readiness: {status}')
        self.stdout.write(
            'Telegram does not expose the registered webhook secret; verify it '
            'matches the private local value.'
        )
        self.stdout.write('No Telegram settings were changed.')

    def _write_status(self, label, passed):
        self.stdout.write(f'{label}: {"configured" if passed else "missing or invalid"}')

    def _write_remote_status(self, label, passed):
        if passed is None:
            status = 'not checked'
        else:
            status = 'yes' if passed else 'no'
        self.stdout.write(f'{label}: {status}')
