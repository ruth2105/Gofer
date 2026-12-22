from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from apps.common.provider_integration import (
    all_providers_ready,
    assert_safe_provider_integration_settings,
    provider_readiness,
)


class Command(BaseCommand):
    help = 'Report local Brevo and SMSHub configuration readiness without sending.'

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
                'SMSHub API key (format)',
                readiness['smshub_api_key'],
            )
        )
        self.stdout.write(
            'SMSHub account approval, KYC, credits, and recipient authorization: '
            'verify manually before live sends.'
        )
        self.stdout.write(
            'Provider credentials and sender format ready: '
            + ('yes' if all_providers_ready(readiness) else 'no')
        )
        self.stdout.write('No provider requests were made.')

    @staticmethod
    def _status(label, is_configured):
        return f'{label}: {"configured" if is_configured else "missing or invalid"}'
