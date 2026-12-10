"""Manually collect configured RSS/JSON scholarship sources."""

import uuid
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.opportunities.models import OpportunitySource
from apps.opportunities.services.scholarship_collector import (
    collect_scholarship_source,
)


class Command(BaseCommand):
    help = (
        'Collect active scholarship sources configured for RSS or JSON feeds. '
        'Collected records remain unverified and unpublished.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--source-id',
            help='Collect one configured source by UUID.',
        )
        parser.add_argument(
            '--due-only',
            action='store_true',
            help='Collect only sources whose interval has elapsed.',
        )

    def handle(self, *args, **options):
        source_id = options['source_id']
        if source_id:
            try:
                parsed_source_id = uuid.UUID(source_id)
            except ValueError as error:
                raise CommandError('--source-id must be a UUID.') from error
            sources = list(
                OpportunitySource.objects.filter(pk=parsed_source_id)
            )
            if not sources:
                raise CommandError('No source exists with the requested ID.')
        else:
            sources = list(
                OpportunitySource.objects.filter(is_active=True).order_by('name')
            )

        candidates = [
            source for source in sources
            if source.is_active
            and (source.collection_config or {}).get('target') == 'scholarship'
        ]
        if source_id and not candidates:
            raise CommandError(
                'The requested source is inactive or is not configured for scholarships.'
            )

        if options['due_only']:
            now = timezone.now()
            candidates = [
                source for source in candidates
                if source.last_success_at is None
                or source.last_success_at <= now - timedelta(
                    hours=source.collection_interval_hours,
                )
            ]

        trigger_type = 'SCHEDULED' if options['due_only'] else 'MANUAL'
        failed = 0
        for source in candidates:
            run = collect_scholarship_source(
                source,
                trigger_type=trigger_type,
            )
            self.stdout.write(
                f'{source.name}: {run.status}; seen={run.records_seen}; '
                f'created={run.records_created}; updated={run.records_updated}; '
                f'unchanged={run.records_unchanged}; '
                f'duplicates={run.records_flagged_duplicate}; '
                f'rejected={run.records_rejected}'
            )
            if run.status == 'FAILED':
                failed += 1

        if not candidates:
            self.stdout.write('No active scholarship sources are due for collection.')
        if failed:
            raise CommandError(f'{failed} scholarship source collection(s) failed.')
