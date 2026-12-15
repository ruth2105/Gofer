import base64
import json
from datetime import timedelta
from urllib.parse import parse_qs
from unittest.mock import patch

from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import PhoneVerificationChallenge, User
from .phone_verification import normalize_ethiopian_mobile
from .sms import SMSConfigurationError, SMSDeliveryError, send_twilio_sms


class EthiopianPhoneNumberTests(SimpleTestCase):
    def test_normalizes_local_and_international_mobile_numbers(self):
        self.assertEqual(
            normalize_ethiopian_mobile('0912 345 678'),
            '+251912345678',
        )
        self.assertEqual(
            normalize_ethiopian_mobile('+251 (91) 234-5678'),
            '+251912345678',
        )
        self.assertEqual(
            normalize_ethiopian_mobile('251712345678'),
            '+251712345678',
        )

    def test_rejects_non_ethiopian_or_invalid_numbers(self):
        for value in ('+14155550123', '+251612345678', '+25191234567', ''):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_ethiopian_mobile(value)


@override_settings(
    TWILIO_ACCOUNT_SID='ACaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
    TWILIO_AUTH_TOKEN='local-test-token',
    TWILIO_FROM_NUMBER='+15005550006',
)
class PhoneVerificationApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email='phone-verification@example.test',
            password='Strong-Test-Password-123!',
            is_verified=True,
        )
        self.client.force_authenticate(user=self.user)

    def request_code(self, phone_number='0912345678'):
        return self.client.post(
            '/api/v1/auth/phone/send-otp/',
            {'phone_number': phone_number},
            format='json',
        )

    @patch('apps.accounts.phone_verification.secrets.randbelow', return_value=123)
    @patch(
        'apps.accounts.phone_verification.send_twilio_sms',
        return_value='SMbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
    )
    def test_sends_hashed_six_digit_code_and_verifies_it_once(self, send_sms, _randbelow):
        response = self.request_code()

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(response.data['status'], 'accepted')
        self.assertEqual(response.data['phone_number'], '+251912345678')
        self.assertNotIn('code', response.data)
        send_sms.assert_called_once()
        self.assertIn('000123', send_sms.call_args.args[1])

        challenge = PhoneVerificationChallenge.objects.get(user=self.user)
        self.assertNotEqual(challenge.otp_hash, '000123')
        self.assertTrue(check_password('000123', challenge.otp_hash))
        self.assertEqual(challenge.phone_number, '+251912345678')
        self.assertEqual(
            challenge.expires_at - challenge.created_at,
            timedelta(minutes=5),
        )
        current_user = self.client.get('/api/v1/auth/me/')
        self.assertFalse(current_user.data['phone_verified'])

        verified = self.client.post(
            '/api/v1/auth/phone/verify-otp/',
            {'code': '000123'},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.assertEqual(verified.data['status'], 'verified')
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.phone_verified_at)
        current_user = self.client.get('/api/v1/auth/me/')
        self.assertTrue(current_user.data['phone_verified'])

        reused = self.client.post(
            '/api/v1/auth/phone/verify-otp/',
            {'code': '000123'},
            format='json',
        )
        self.assertEqual(reused.status_code, status.HTTP_200_OK)
        self.assertEqual(reused.data['status'], 'already_verified')
        challenge.refresh_from_db()
        self.assertEqual(challenge.otp_hash, '')
        self.assertIsNotNone(challenge.consumed_at)

    @patch('apps.accounts.phone_verification.secrets.randbelow', return_value=456)
    @patch(
        'apps.accounts.phone_verification.send_twilio_sms',
        return_value='SMcccccccccccccccccccccccccccccccc',
    )
    def test_expired_code_is_rejected(self, _send_sms, _randbelow):
        self.request_code()
        challenge = PhoneVerificationChallenge.objects.get(user=self.user)
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=('expires_at',))

        response = self.client.post(
            '/api/v1/auth/phone/verify-otp/',
            {'code': '000456'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['status'], 'expired')
        self.user.refresh_from_db()
        self.assertIsNone(self.user.phone_verified_at)

    @override_settings(PHONE_OTP_MAX_ATTEMPTS=2)
    @patch('apps.accounts.phone_verification.secrets.randbelow', return_value=789)
    @patch(
        'apps.accounts.phone_verification.send_twilio_sms',
        return_value='SMdddddddddddddddddddddddddddddddd',
    )
    def test_failed_attempt_limit_locks_the_challenge(self, _send_sms, _randbelow):
        self.request_code()
        endpoint = '/api/v1/auth/phone/verify-otp/'

        first = self.client.post(endpoint, {'code': '111111'}, format='json')
        second = self.client.post(endpoint, {'code': '222222'}, format='json')
        correct_after_lock = self.client.post(
            endpoint,
            {'code': '000789'},
            format='json',
        )

        self.assertEqual(first.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(second.data['status'], 'locked')
        self.assertEqual(correct_after_lock.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    @override_settings(PHONE_OTP_MAX_SENDS_PER_HOUR=1)
    @patch('apps.accounts.phone_verification.secrets.randbelow', return_value=123)
    @patch(
        'apps.accounts.phone_verification.send_twilio_sms',
        return_value='SMeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',
    )
    def test_send_cooldown_and_hourly_limit(self, send_sms, _randbelow):
        self.assertEqual(self.request_code().status_code, status.HTTP_202_ACCEPTED)
        cooled_down = self.request_code()
        self.assertEqual(cooled_down.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(cooled_down.data['status'], 'cooldown')

        challenge = PhoneVerificationChallenge.objects.get(user=self.user)
        challenge.last_sent_at = timezone.now() - timedelta(seconds=61)
        challenge.save(update_fields=('last_sent_at',))
        rate_limited = self.request_code()
        self.assertEqual(rate_limited.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(rate_limited.data['status'], 'rate_limited')
        self.assertEqual(send_sms.call_count, 1)

    def test_invalid_number_and_anonymous_send_are_rejected(self):
        invalid = self.request_code('+14155550123')
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        anonymous = self.client_class().post(
            '/api/v1/auth/phone/send-otp/',
            {'phone_number': '+251912345678'},
            format='json',
        )
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch('apps.accounts.phone_verification.secrets.randbelow', return_value=123)
    @patch(
        'apps.accounts.phone_verification.send_twilio_sms',
        side_effect=SMSDeliveryError('provider detail and message code'),
    )
    def test_delivery_failure_does_not_expose_code_or_provider_details(
        self,
        _send_sms,
        _randbelow,
    ):
        with self.assertLogs('apps.accounts.phone_verification', level='ERROR') as logs:
            response = self.request_code()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn('000123', str(response.data))
        self.assertNotIn('provider detail', str(response.data))
        self.assertNotIn('000123', '\n'.join(logs.output))
        self.assertNotIn('provider detail', '\n'.join(logs.output))

    def test_changing_phone_clears_previous_verified_status(self):
        self.user.phone_number = '+251912345678'
        self.user.phone_verified_at = timezone.now()
        self.user.save(update_fields=('phone_number', 'phone_verified_at'))

        response = self.client.patch(
            '/api/v1/auth/me/',
            {'phone_number': '+251712345678'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone_number, '+251712345678')
        self.assertIsNone(self.user.phone_verified_at)


class TwilioTransportTests(SimpleTestCase):
    @override_settings(
        TWILIO_ACCOUNT_SID='ACaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        TWILIO_AUTH_TOKEN='local-test-token',
        TWILIO_FROM_NUMBER='+15005550006',
        SMS_TIMEOUT=7,
    )
    @patch('apps.accounts.sms.urlopen')
    def test_posts_sms_over_https_with_authenticated_credentials(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.status = 201
        response.read.return_value = json.dumps({
            'sid': 'SMffffffffffffffffffffffffffffffff',
            'status': 'queued',
        }).encode('utf-8')

        sid = send_twilio_sms('+251912345678', 'test SMS body')

        self.assertEqual(sid, 'SMffffffffffffffffffffffffffffffff')
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.startswith('https://api.twilio.com/'))
        self.assertEqual(urlopen.call_args.kwargs['timeout'], 7)
        self.assertEqual(
            request.get_header('Authorization'),
            'Basic ' + base64.b64encode(
                b'ACaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa:local-test-token'
            ).decode('ascii'),
        )
        self.assertEqual(
            parse_qs(request.data.decode('utf-8')),
            {
                'To': ['+251912345678'],
                'From': ['+15005550006'],
                'Body': ['test SMS body'],
            },
        )

    @override_settings(
        TWILIO_ACCOUNT_SID='ACaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        TWILIO_AUTH_TOKEN='local-test-token',
        TWILIO_FROM_NUMBER='GOFER EXAM',
    )
    @patch('apps.accounts.sms.urlopen')
    def test_accepts_alphanumeric_sender_id_for_registered_routes(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.status = 201
        response.read.return_value = json.dumps({
            'sid': 'SMffffffffffffffffffffffffffffffff',
            'status': 'queued',
        }).encode('utf-8')

        send_twilio_sms('+251912345678', 'test SMS body')

        request = urlopen.call_args.args[0]
        self.assertEqual(
            parse_qs(request.data.decode('utf-8'))['From'],
            ['GOFER EXAM'],
        )

    @override_settings(
        TWILIO_ACCOUNT_SID='',
        TWILIO_AUTH_TOKEN='',
        TWILIO_FROM_NUMBER='',
    )
    @patch('apps.accounts.sms.urlopen')
    def test_missing_credentials_fail_without_network_request(self, urlopen):
        with self.assertRaises(SMSConfigurationError):
            send_twilio_sms('+251912345678', 'test')
        urlopen.assert_not_called()
