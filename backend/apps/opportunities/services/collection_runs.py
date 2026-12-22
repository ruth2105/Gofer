from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.opportunities.models import CollectionRun, OpportunitySource


STALE_RUN_TIMEOUT = timedelta(minutes=30)


def start_collection_run(source, *, trigger_type, collector_version):
    now = timezone.now()
    stale_before = now - STALE_RUN_TIMEOUT

    with transaction.atomic():
        locked_source = OpportunitySource.objects.select_for_update().get(
            pk=source.pk,
        )
        running_runs = CollectionRun.objects.filter(
            source=locked_source,
            status='RUNNING',
        )
        active_run_exists = False

        for running_run in running_runs:
            if running_run.started_at <= stale_before:
                running_run.status = 'FAILED'
                running_run.finished_at = now
                running_run.error_count += 1
                running_run.error_summary = {'error_code': 'stale_run_recovered'}
                running_run.save(update_fields=(
                    'status',
                    'finished_at',
                    'error_count',
                    'error_summary',
                ))
            else:
                active_run_exists = True

        if active_run_exists:
            return CollectionRun.objects.create(
                source=locked_source,
                trigger_type=trigger_type,
                status='CANCELLED',
                started_at=now,
                finished_at=now,
                error_count=1,
                error_summary={'error_code': 'source_collection_already_running'},
                collector_version=collector_version,
            )

        return CollectionRun.objects.create(
            source=locked_source,
            trigger_type=trigger_type,
            collector_version=collector_version,
        )
