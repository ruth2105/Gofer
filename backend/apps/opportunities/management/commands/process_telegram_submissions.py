from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.opportunities.models import TelegramAnnouncementDraft
from apps.opportunities.services.telegram_intake import process_submission


class Command(BaseCommand):
    help = 'Extract and search pending Telegram opportunity submissions.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=20)

    def handle(self, *args, **options):
        limit = options['limit']
        if limit < 1 or limit > 100:
            self.stderr.write(self.style.ERROR('--limit must be between 1 and 100.'))
            return

        stale_before = timezone.now() - timedelta(minutes=10)
        candidates = TelegramAnnouncementDraft.objects.filter(
            status='PENDING',
        ).filter(
            Q(processing_status__in=('PENDING', 'FAILED'))
            | Q(
                processing_status='RUNNING',
                processing_started_at__lt=stale_before,
            )
        ).order_by('created_at').values_list('pk', flat=True)[:limit]

        processed = 0
        failed = 0
        for submission_id in candidates:
            submission = process_submission(submission_id)
            processed += 1
            failed += submission.processing_status == 'FAILED'

        self.stdout.write(self.style.SUCCESS(
            f'Processed {processed} Telegram submission(s); {failed} failed.'
        ))
