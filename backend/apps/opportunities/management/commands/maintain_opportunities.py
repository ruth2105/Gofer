from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.opportunities.models import Opportunity, OpportunitySourceRecord
from apps.scholarships.models import Scholarship


class Command(BaseCommand):
    help = (
        'Expire deadlines and keep linked opportunity records consistent. '
        'This command does not publish or delete records.'
    )

    def handle(self, *args, **options):
        today = timezone.localdate()

        with transaction.atomic():
            expired_scholarships = Scholarship.objects.filter(
                application_deadline__lt=today,
            ).exclude(status='EXPIRED').update(
                status='EXPIRED',
                is_published=False,
                updated_at=timezone.now(),
            )

            expired_opportunities = Opportunity.objects.filter(
                application_deadline__lt=today,
            ).exclude(status='EXPIRED').update(
                status='EXPIRED',
                is_published=False,
                updated_at=timezone.now(),
            )

            expired_records = OpportunitySourceRecord.objects.filter(
                normalized_deadline__lt=today,
            ).exclude(
                verification_status='EXPIRED',
            ).update(
                verification_status='EXPIRED',
                source_status='REMOVED',
                verified_at=None,
                verified_by=None,
                updated_at=timezone.now(),
            )

        self.stdout.write(
            'Maintenance complete: '
            f'expired_scholarships={expired_scholarships}; '
            f'expired_opportunities={expired_opportunities}; '
            f'expired_source_records={expired_records}; '
            f'date={today.isoformat()}'
        )
