from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.common.provider_integration import (
    all_providers_ready,
    assert_safe_provider_integration_settings,
    provider_readiness,
)


class Command(BaseCommand):
    help = 'Migrate the ephemeral database and run the local provider-integration server.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--confirm-ethiopia-sender-registration',
            action='store_true',
            help='Confirm the configured alphanumeric Sender ID is registered for Ethiopia.',
        )

    def handle(self, *args, **options):
        try:
            assert_safe_provider_integration_settings()
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from None

        if not all_providers_ready(provider_readiness()):
            raise CommandError(
                'Provider settings are incomplete. Run provider_integration_readiness '
                'and configure missing values before starting the server.'
            )
        if not options['confirm_ethiopia_sender_registration']:
            raise CommandError(
                'Confirm in Twilio Console that the alphanumeric Sender ID is registered '
                'for Ethiopia, then pass --confirm-ethiopia-sender-registration.'
            )

        self.stdout.write(
            'Applying migrations only to this process in-memory SQLite database.'
        )
        call_command('migrate', interactive=False)
        self.stdout.write(
            self.style.SUCCESS(
                'Starting local server at http://127.0.0.1:8000 '
                '(no reload, single thread, ephemeral database).'
            )
        )
        call_command(
            'runserver',
            '127.0.0.1:8000',
            use_reloader=False,
            use_threading=False,
        )
