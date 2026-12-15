from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from apps.common.provider_integration import (
    all_providers_ready,
    assert_safe_provider_integration_settings,
    provider_readiness,
)


class Command(BaseCommand):
    help = 'Report local Brevo and Twilio configuration readiness without sending.'

    def handle(self, *args, **options):
        try:
            assert_safe_provider_integration_settings()
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from None

        readiness = provider_readiness()
        self.stdout.write('Provider integration safety: PASS')
        self.stdout.write('Settings module: isolated integration settings')
        self.stdout.write('Database: in-memory SQLite')
        self.stdout.write('Email backend: Brevo')
        self.stdout.write(self._status('Brevo API key', readiness['brevo_api_key']))
        self.stdout.write(
            self._status(
                'Brevo sender address (valid format)',
                readiness['brevo_sender'],
            )
        )
        self.stdout.write(
            self._status(
                'Twilio account SID (valid format)',
                readiness['twilio_account_sid'],
            )
        )
        self.stdout.write(
            self._status('Twilio auth token', readiness['twilio_auth_token'])
        )
        self.stdout.write(
            self._status(
                'Twilio sender (E.164 or alphanumeric format)',
                readiness['twilio_sender'],
            )
        )
        self.stdout.write(
            self._status(
                'Ethiopia-compatible alphanumeric sender format',
                readiness['twilio_ethiopia_sender_format'],
            )
        )
        self.stdout.write(
            'Ethiopia Sender ID registration: manual Twilio Console confirmation required'
        )
        self.stdout.write(
            'Provider credentials and Ethiopia sender format ready: '
            + ('yes' if all_providers_ready(readiness) else 'no')
        )
        self.stdout.write('No provider requests were made.')

    @staticmethod
    def _status(label, is_configured):
        return f'{label}: {"configured" if is_configured else "missing or invalid"}'
