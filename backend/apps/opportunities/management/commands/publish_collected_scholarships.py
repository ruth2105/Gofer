from django.core.management.base import BaseCommand, CommandError

from apps.opportunities.models import OpportunitySourceRecord


class Command(BaseCommand):
    help = 'Show collected scholarship drafts awaiting manual review.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Deprecated; automatic verification and publication are disabled.',
        )

    def handle(self, *args, **options):
        if options['apply']:
            raise CommandError(
                'Automatic verification and publication are disabled. '
                'Review source records in Django admin, verify them as an '
                'administrator, then publish the scholarship explicitly.'
            )

        records = (
            OpportunitySourceRecord.objects
            .filter(
                scholarship__isnull=False,
                source_status='AVAILABLE',
                verification_status='NEEDS_REVIEW',
            )
        )

        self.stdout.write(
            f'{records.count()} scholarship record(s) are awaiting manual review. '
            'No records were changed.'
        )
