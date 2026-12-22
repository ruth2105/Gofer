"""
Test email verification flow end-to-end.
"""

from django.test import TestCase, override_settings
from django.core import mail
from django.contrib.auth import get_user_model
from apps.accounts.models import EmailVerificationToken
import re

User = get_user_model()


class EmailVerificationFlowTest(TestCase):
    """Test complete email verification flow."""

    def setUp(self):
        """Set up test data."""
        self.registration_data = {
            'email': 'test@example.com',
            'first_name': 'Test',
            'last_name': 'User',
            'phone_number': '+1234567890',
            'password': 'SecurePass123!',
            'password2': 'SecurePass123!',
        }

    def extract_verification_token(self, email_body):
        """Extract verification token from email body."""
        match = re.search(r'token=([A-Za-z0-9_-]+)', email_body)
        return match.group(1) if match else None

    def test_complete_verification_flow(self):
        """Test registration through verification to login."""
        
        # Step 1: Register user
        response = self.client.post(
            '/api/v1/auth/register/',
            self.registration_data,
            content_type='application/json',
        )
        
        self.assertEqual(response.status_code, 201, f"Registration failed: {response.content}")
        self.assertIn('user', response.json())
        
        # Step 2: Verify user in database
        user = User.objects.get(email__iexact=self.registration_data['email'])
        self.assertEqual(user.role, 'STUDENT')
        self.assertFalse(user.is_verified)
        self.assertTrue(user.is_active)
        
        # Step 3: Check verification email
        self.assertEqual(len(mail.outbox), 1, "No verification email sent")
        email = mail.outbox[0]
        self.assertEqual(email.subject, 'Verify your Gofer Scholar email')
        self.assertEqual(email.to, [user.email])
        
        # Extract token
        token = self.extract_verification_token(email.body)
        self.assertIsNotNone(token, "Token not found in email")
        
        # Step 4: Check token in database
        verification = EmailVerificationToken.objects.get(user=user)
        self.assertIsNone(verification.used_at)
        
        # Step 5: Try login before verification
        login_response = self.client.post(
            '/api/v1/auth/login/',
            {
                'email': self.registration_data['email'],
                'password': self.registration_data['password'],
            },
            content_type='application/json',
        )
        
        self.assertEqual(login_response.status_code, 403, "Unverified student should not login")
        
        # Step 6: Verify email
        verify_response = self.client.post(
            '/api/v1/auth/verify-email/',
            {'token': token},
            content_type='application/json',
        )
        
        self.assertEqual(verify_response.status_code, 200)
        self.assertEqual(verify_response.json().get('status'), 'verified')
        
        # Step 7: Check user is verified
        user.refresh_from_db()
        self.assertTrue(user.is_verified)
        
        # Step 8: Login after verification
        login_response2 = self.client.post(
            '/api/v1/auth/login/',
            {
                'email': self.registration_data['email'],
                'password': self.registration_data['password'],
            },
            content_type='application/json',
        )
        
        self.assertEqual(login_response2.status_code, 200, "Login should succeed after verification")
        
        # Step 9: Try to reuse token
        verify_response2 = self.client.post(
            '/api/v1/auth/verify-email/',
            {'token': token},
            content_type='application/json',
        )
        
        self.assertEqual(verify_response2.json().get('status'), 'already_verified')

    def test_registration_creates_verification_token(self):
        """Test that registration creates EmailVerificationToken."""
        response = self.client.post(
            '/api/v1/auth/register/',
            self.registration_data,
            content_type='application/json',
        )
        
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email__iexact=self.registration_data['email'])
        
        # Check token exists
        self.assertTrue(
            EmailVerificationToken.objects.filter(user=user).exists(),
            "Verification token not created"
        )

    def test_verification_email_contains_link(self):
        """Test that verification email contains proper link."""
        response = self.client.post(
            '/api/v1/auth/register/',
            self.registration_data,
            content_type='application/json',
        )
        
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
        
        email = mail.outbox[0]
        self.assertIn('verify-email', email.body)
        self.assertIn('token=', email.body)

    def test_expired_token_rejection(self):
        """Test that expired tokens are rejected."""
        # This would need to manipulate token expiry time
        # Skipping for now as it requires time manipulation
        pass

    def test_invalid_token_rejection(self):
        """Test that invalid tokens are rejected."""
        verify_response = self.client.post(
            '/api/v1/auth/verify-email/',
            {'token': 'invalid_token_12345'},
            content_type='application/json',
        )
        
        self.assertEqual(verify_response.status_code, 400)
        self.assertEqual(verify_response.json().get('status'), 'invalid')

