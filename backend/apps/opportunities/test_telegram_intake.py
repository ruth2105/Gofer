import io
import json
from datetime import date, timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import SecurityAuditEvent, User
from apps.scholarships.models import Scholarship

from .models import (
    Opportunity,
    OpportunitySource,
    OpportunitySourceRecord,
    TelegramAnnouncementDraft,
    TelegramSubmissionEvent,
)
from .querysets import public_opportunities
from .services.telegram_intake import (
    OfficialSearchError,
    extract_opportunity_data,
    process_submission,
)


def create_draft(*, update_id=9001, message_id=91, extracted_data=None):
    return TelegramAnnouncementDraft.objects.create(
        telegram_update_id=update_id,
        telegram_chat_id=-1001234567890,
        telegram_message_id=message_id,
        channel_username='goferscholars',
        message_date=timezone.now(),
        announcement_url=f'https://t.me/goferscholars/{message_id}',
        message_text='Official University Fellowship\nApply by 31 December 2099',
        extracted_data=extracted_data or {},
    )


def complete_extracted_data(category='FELLOWSHIP'):
    return {
        'title': 'Official University Fellowship',
        'category': category,
        'organization': 'Official University',
        'country': 'Ethiopia',
        'audience': 'Graduate students',
        'benefits': 'Tuition and stipend',
        'eligibility': 'Applicants must hold a bachelor degree.',
        'application_deadline': (date.today() + timedelta(days=30)).isoformat(),
        'application_url': 'https://official.example.edu/apply',
        'description': 'A fellowship offered by the official university.',
        'required_documents': ['CV', 'Transcript'],
    }


class TelegramExtractionTests(TestCase):
    def test_extracts_only_present_fields_and_keeps_unknown_fields_unknown(self):
        data, missing = extract_opportunity_data(
            'Example University Scholarship\n'
            'Organization: Example University\n'
            'Deadline: 31 December 2099\n'
            'Benefits: Tuition support\n'
            'Apply: https://example.edu/apply'
        )

        self.assertEqual(data['category'], 'SCHOLARSHIP')
        self.assertEqual(data['title'], 'Example University Scholarship')
        self.assertEqual(data['organization'], 'Example University')
        self.assertEqual(data['application_deadline'], '2099-12-31')
        self.assertEqual(data['application_url'], 'https://example.edu/apply')
        self.assertIsNone(data['audience'])
        self.assertIsNone(data['eligibility'])
        self.assertIn('eligibility', missing)
        self.assertIsNone(data['required_documents'])

    def test_telegram_and_malformed_links_are_not_application_links(self):
        data, _ = extract_opportunity_data(
            'Example University Scholarship\n'
            'https://t.me/goferscholars/44\n'
            'https://official.example.edu:invalid/apply\n'
            'https://[broken'
        )

        self.assertIsNone(data['application_url'])

    @patch('apps.opportunities.services.telegram_intake.search_official_sources')
    def test_search_candidates_remain_needs_review_until_an_admin_verifies(self, search):
        OpportunitySource.objects.create(
            name='Official University',
            organization='Official University',
            base_url='https://official.example.edu/',
            source_type='UNIVERSITY',
            collection_method='API',
            is_active=True,
        )
        search.return_value = [{
            'title': 'Official University Fellowship',
            'url': 'https://official.example.edu/fellowships/',
            'snippet': 'A fellowship for graduate students with tuition support.',
            'registered_source_id': None,
            'registered_source_name': None,
            'official_domain_hint': True,
        }]
        draft = create_draft(extracted_data=complete_extracted_data())

        processed = process_submission(draft.pk)

        self.assertEqual(processed.verification_status, 'NEEDS_REVIEW')
        self.assertEqual(processed.processing_status, 'SUCCEEDED')
        self.assertEqual(len(processed.verification_evidence), 1)
        self.assertFalse(processed.opportunity_id)
        self.assertFalse(processed.scholarship_id)
        self.assertEqual(
            processed.extracted_data['eligibility'],
            'Applicants must hold a bachelor degree.',
        )
        self.assertTrue(
            TelegramSubmissionEvent.objects.filter(
                submission=processed,
                action='SEARCHED',
            ).exists()
        )

    @patch('apps.opportunities.services.telegram_intake.search_official_sources')
    def test_search_failure_is_visible_and_retryable(self, search):
        search.side_effect = OfficialSearchError('Search key is missing.')
        draft = create_draft(extracted_data=complete_extracted_data())

        processed = process_submission(draft.pk)

        self.assertEqual(processed.verification_status, 'SOURCE_UNAVAILABLE')
        self.assertEqual(processed.processing_status, 'FAILED')
        self.assertEqual(processed.last_processing_error, 'Search key is missing.')
        self.assertTrue(
            TelegramSubmissionEvent.objects.filter(
                submission=processed,
                action='PROCESSING_FAILED',
            ).exists()
        )

    @override_settings(TELEGRAM_SEARCH_API_KEY='mock-search-key')
    @patch('apps.opportunities.services.telegram_intake.urlopen')
    def test_brave_search_response_is_parsed_without_a_live_request(self, open_url):
        open_url.return_value = io.BytesIO(json.dumps({
            'web': {
                'results': [{
                    'title': 'Official opportunity',
                    'url': 'https://official.example.edu/program/',
                    'description': 'Applications are open.',
                }],
            },
        }).encode('utf-8'))

        from .services.telegram_intake import search_official_sources
        results = search_official_sources('Official opportunity', 'Example University')

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['title'], 'Official opportunity')
        request = open_url.call_args.args[0]
        self.assertEqual(
            request.get_header('X-subscription-token'),
            'mock-search-key',
        )

    @patch('apps.opportunities.services.telegram_intake.search_official_sources')
    def test_duplicate_opportunity_is_linked_and_not_verified(self, search):
        duplicate = Opportunity.objects.create(
            title='Official University Fellowship',
            organization='Official University',
            description='Existing listing',
            category='FELLOWSHIP',
            application_url='https://official.example.edu/apply',
            official_website='https://official.example.edu/',
        )
        search.return_value = []
        draft = create_draft(extracted_data=complete_extracted_data())

        processed = process_submission(draft.pk)

        self.assertEqual(processed.verification_status, 'DUPLICATE')
        self.assertEqual(processed.duplicate_opportunity, duplicate)


class TelegramSubmissionAdminApiTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='telegram-admin@example.test',
            password='SecurePassword123!',
            role='ADMIN',
        )
        self.student = User.objects.create_user(
            email='telegram-student@example.test',
            password='SecurePassword123!',
            role='STUDENT',
        )
        self.source = OpportunitySource.objects.create(
            name='Official University',
            organization='Official University',
            base_url='https://official.example.edu/',
            source_type='UNIVERSITY',
            collection_method='API',
            is_active=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.draft = create_draft(
            extracted_data=complete_extracted_data(),
        )
        self.draft.processing_status = 'SUCCEEDED'
        self.draft.verification_status = 'NEEDS_REVIEW'
        self.draft.save(update_fields=('processing_status', 'verification_status'))
        self.detail_url = (
            f'/api/v1/opportunities/admin/telegram-submissions/{self.draft.pk}/'
        )

    def test_non_admin_cannot_read_or_moderate_submissions(self):
        self.client.force_authenticate(self.student)

        list_response = self.client.get(
            '/api/v1/opportunities/admin/telegram-submissions/'
        )
        verify_response = self.client.post(
            f'{self.detail_url}verify/',
            {
                'official_source_url': 'https://official.example.edu/fellowships/',
                'official_application_url': 'https://official.example.edu/apply',
            },
            format='json',
        )

        self.assertEqual(list_response.status_code, 403)
        self.assertEqual(verify_response.status_code, 403)

    def test_opportunity_requires_verification_then_approval_before_publication(self):
        verify_response = self.client.post(
            f'{self.detail_url}verify/',
            {
                'official_source_url': 'https://official.example.edu/fellowships/',
                'official_application_url': 'https://official.example.edu/apply',
            },
            format='json',
        )
        self.assertEqual(verify_response.status_code, 200, verify_response.content)
        self.assertEqual(verify_response.data['verification_status'], 'VERIFIED')
        self.assertFalse(Opportunity.objects.filter(title='Official University Fellowship').exists())

        approve_response = self.client.post(f'{self.detail_url}approve/', {}, format='json')
        self.assertEqual(approve_response.status_code, 200, approve_response.content)
        self.assertEqual(approve_response.data['status'], 'APPROVED')
        listing = Opportunity.objects.get(title='Official University Fellowship')
        self.assertFalse(listing.is_published)
        record = OpportunitySourceRecord.objects.get(opportunity=listing)
        self.assertEqual(record.verification_status, 'VERIFIED')
        self.assertEqual(record.verified_by, self.admin)

        publish_response = self.client.post(f'{self.detail_url}publish/', {}, format='json')
        self.assertEqual(publish_response.status_code, 200, publish_response.content)
        listing.refresh_from_db()
        self.assertTrue(listing.is_published)
        self.assertTrue(public_opportunities().filter(pk=listing.pk).exists())
        self.assertEqual(publish_response.data['status'], 'PUBLISHED')
        self.assertTrue(
            SecurityAuditEvent.objects.filter(
                action='ADMIN_TELEGRAM_SUBMISSION_PUBLISHED',
                actor=self.admin,
            ).exists()
        )

    def test_scholarship_submission_uses_the_existing_scholarship_catalogue(self):
        extracted = complete_extracted_data(category='SCHOLARSHIP')
        extracted['application_url'] = None
        self.draft.extracted_data = extracted
        self.draft.save(update_fields=('extracted_data',))

        verify_response = self.client.post(
            f'{self.detail_url}verify/',
            {
                'official_source_url': 'https://official.example.edu/scholarships/',
                'official_application_url': '',
            },
            format='json',
        )
        self.assertEqual(verify_response.status_code, 200, verify_response.content)
        approve_response = self.client.post(f'{self.detail_url}approve/', {}, format='json')
        self.assertEqual(approve_response.status_code, 200, approve_response.content)
        scholarship = Scholarship.objects.get(name='Official University Fellowship')
        self.assertFalse(scholarship.is_published)
        self.assertTrue(
            OpportunitySourceRecord.objects.filter(
                scholarship=scholarship,
                verification_status='VERIFIED',
            ).exists()
        )

        publish_response = self.client.post(f'{self.detail_url}publish/', {}, format='json')
        self.assertEqual(publish_response.status_code, 200, publish_response.content)
        scholarship.refresh_from_db()
        self.assertTrue(scholarship.is_published)
        self.assertEqual(str(publish_response.data['scholarship']), str(scholarship.pk))

    def test_admin_cannot_verify_a_domain_not_registered_as_active(self):
        self.source.is_active = False
        self.source.save(update_fields=('is_active',))

        response = self.client.post(
            f'{self.detail_url}verify/',
            {
                'official_source_url': 'https://official.example.edu/fellowships/',
                'official_application_url': 'https://official.example.edu/apply',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('Register and activate', str(response.data))

    @patch('apps.opportunities.services.telegram_intake.search_official_sources')
    def test_retry_search_preserves_admin_edits_to_extracted_facts(self, search):
        edited = complete_extracted_data()
        edited['title'] = 'Administrator corrected title'
        update_response = self.client.patch(
            self.detail_url,
            {'extracted_data': edited},
            format='json',
        )
        self.assertEqual(update_response.status_code, 200, update_response.content)
        search.return_value = []

        retry_response = self.client.post(
            f'{self.detail_url}retry-search/',
            {},
            format='json',
        )

        self.assertEqual(retry_response.status_code, 200, retry_response.content)
        self.assertEqual(
            retry_response.data['extracted_data']['title'],
            'Administrator corrected title',
        )
        search.assert_called_once_with(
            'Administrator corrected title',
            'Official University',
        )
