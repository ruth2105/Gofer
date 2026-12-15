import uuid

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from datetime import timedelta

from apps.opportunities.models import OpportunitySource
from apps.opportunities.services.opportunity_collector import (
    collect_opportunity_source,
)


class Command(BaseCommand):
    help = 'Collect active RSS or JSON sources configured for general opportunities.'

    def add_arguments(self, parser):
        parser.add_argument('--source-id')
        parser.add_argument('--due-only', action='store_true')
        parser.add_argument(
            '--include-inactive',
            action='store_true',
            help='Manually test one inactive source; requires --source-id.',
        )

    def handle(self, *args, **options):
        if options['include_inactive'] and not options['source_id']:
            raise CommandError('--include-inactive requires --source-id.')
        if options['include_inactive'] and options['due_only']:
            raise CommandError('--include-inactive cannot be used with --due-only.')
        if options['source_id']:
            try:
                source_id = uuid.UUID(options['source_id'])
            except ValueError as error:
                raise CommandError('--source-id must be a UUID.') from error
            sources = list(OpportunitySource.objects.filter(pk=source_id))
            if not sources:
                raise CommandError('No source exists with the requested ID.')
        else:
            sources = list(OpportunitySource.objects.filter(is_active=True).order_by('name'))

        candidates = [
            source
            for source in sources
            if (source.is_active or options['include_inactive'])
            and (source.collection_config or {}).get('target') == 'opportunity'
        ]
        if options['source_id'] and not candidates:
            raise CommandError(
                'The requested source is inactive or is not configured for opportunities. '
                'Use --include-inactive for a manual test collection.'
            )
        if options['due_only']:
            now = timezone.now()
            candidates = [
                source
                for source in candidates
                if source.last_success_at is None
                or source.last_success_at <= now - timedelta(
                    hours=source.collection_interval_hours
                )
            ]

        for source in candidates:
            run = collect_opportunity_source(
                source,
                trigger_type='SCHEDULED' if options['due_only'] else 'MANUAL',
                allow_inactive=options['include_inactive'],
            )
            self.stdout.write(
                f'{source.name}: {run.status}; seen={run.records_seen}; '
                f'created={run.records_created}; updated={run.records_updated}; '
                f'unchanged={run.records_unchanged}; rejected={run.records_rejected}'
            )

        if not candidates:
            self.stdout.write('No active general-opportunity sources are due for collection.')
