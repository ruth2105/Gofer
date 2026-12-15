from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.opportunities.models import (
    Opportunity,
    TelegramAnnouncementDraft,
    TelegramSubmissionEvent,
)
from apps.scholarships.models import Scholarship


class MaintainOpportunitiesCommandTests(TestCase):
    def test_maintenance_expires_past_deadlines_and_unpublishes_them(self):
        past = timezone.localdate() - timedelta(days=1)
        opportunity = Opportunity.objects.create(
            title='Past opportunity',
            description='Past opportunity description',
            organization='Example organization',
            country='Ethiopia',
            category='JOB',
            application_deadline=past,
            status='OPEN',
        )
        scholarship = Scholarship.objects.create(
            name='Past scholarship',
            short_description='Past scholarship description',
            description='Past scholarship description',
            provider='Example provider',
            country='Ethiopia',
            application_deadline=past,
            status='OPEN',
        )
        telegram_submission = TelegramAnnouncementDraft.objects.create(
            telegram_update_id=3001,
            telegram_chat_id=-1001234567890,
            telegram_message_id=301,
            channel_username='goferscholars',
            message_date=timezone.now(),
            announcement_url='https://t.me/goferscholars/301',
            message_text='An expired opportunity.',
            extracted_data={'application_deadline': past.isoformat()},
            verification_status='NEEDS_REVIEW',
        )

        call_command('maintain_opportunities', stdout=StringIO())

        opportunity.refresh_from_db()
        scholarship.refresh_from_db()
        self.assertEqual(opportunity.status, 'EXPIRED')
        self.assertFalse(opportunity.is_published)
        self.assertEqual(scholarship.status, 'EXPIRED')
        self.assertFalse(scholarship.is_published)
        telegram_submission.refresh_from_db()
        self.assertEqual(telegram_submission.verification_status, 'EXPIRED')
        self.assertTrue(
            TelegramSubmissionEvent.objects.filter(
                submission=telegram_submission,
                action='EXPIRED',
            ).exists()
        )
