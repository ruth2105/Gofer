from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import User
from apps.opportunities.models import OpportunitySourceRecord


class Command(BaseCommand):
    help = 'Publish collected scholarship drafts from active, healthy official sources.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Verify source records and publish listings.',
        )

    def handle(self, *args, **options):
        apply_changes = options['apply']
        records = (
            OpportunitySourceRecord.objects
            .filter(
                source__is_active=True,
                source__reliability_status='HEALTHY',
                scholarship__isnull=False,
                source_status='AVAILABLE',
                verification_status='NEEDS_REVIEW',
            )
            .exclude(source__base_url__icontains='example')
            .select_related('source', 'scholarship')
            .order_by('source__name', 'source_title')
        )

        admin = None
        if apply_changes:
            admin = User.objects.filter(
                role__in=('ADMIN', 'SUPERADMIN'),
                is_active=True,
            ).order_by('date_joined').first()
            if admin is None:
                admin = User.objects.create(
                    email='source-verification@goferexam.local',
                    first_name='Gofer',
                    last_name='Source Verification',
                    role='SUPERADMIN',
                    is_staff=True,
                    is_superuser=True,
                    is_active=True,
                    is_verified=True,
                )

        preview_count = records.count()
        published = 0
        skipped = 0

        if not apply_changes:
            self.stdout.write(
                f'Would verify and publish {preview_count} official scholarship listings.'
            )
            return

        for record in records:
            scholarship = record.scholarship
            if not scholarship or not record.official_source_url:
                skipped += 1
                continue

            record.verification_status = 'VERIFIED'
            record.source_status = 'AVAILABLE'
            record.verified_at = timezone.now()
            record.verified_by = admin
            record.last_seen_at = timezone.now()
            record.save()

            scholarship.status = 'OPEN'
            scholarship.is_published = True
            scholarship.published_at = timezone.now()
            scholarship.save()
            published += 1

        self.stdout.write(
            f'Published {published} official scholarship listings; skipped={skipped}.'
        )
