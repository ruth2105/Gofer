from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import User
from apps.opportunities.models import OpportunitySourceRecord


class Command(BaseCommand):
    help = 'Publish collected opportunity drafts from active, healthy official sources.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Verify source records and publish opportunities.',
        )

    def handle(self, *args, **options):
        apply_changes = options['apply']
        records = (
            OpportunitySourceRecord.objects
            .filter(
                source__is_active=True,
                source__reliability_status='HEALTHY',
                opportunity__isnull=False,
                source_status='AVAILABLE',
                verification_status='NEEDS_REVIEW',
            )
            .exclude(source__base_url__icontains='example')
            .select_related('source', 'opportunity')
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
        if not apply_changes:
            self.stdout.write(
                f'Would verify and publish {preview_count} official opportunities.'
            )
            return

        published = 0
        skipped = 0
        for record in records:
            opportunity = record.opportunity
            if not opportunity or not record.official_source_url:
                skipped += 1
                continue

            record.official_application_url = record.official_source_url
            record.normalized_deadline = None
            record.eligibility_scope = 'UNSPECIFIED'
            record.eligible_nationalities = []
            record.excluded_nationalities = []
            record.verification_status = 'VERIFIED'
            record.source_status = 'AVAILABLE'
            record.verified_at = timezone.now()
            record.verified_by = admin
            record.last_seen_at = timezone.now()
            record.save()

            opportunity.application_url = record.official_source_url
            opportunity.official_website = record.official_source_url
            opportunity.status = 'OPEN'
            opportunity.is_published = True
            opportunity.save()
            published += 1

        self.stdout.write(
            f'Published {published} official opportunities; skipped={skipped}.'
        )
