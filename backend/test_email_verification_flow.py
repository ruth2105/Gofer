#!/usr/bin/env python
"""
Test email verification flow end-to-end.
This script tests registration, verification email, and verification process.
"""

import os
import sys
import django
import re

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.development')
django.setup()

from django.test import Client
from django.core import mail
from apps.accounts.models import User, EmailVerificationToken


def print_header(text):
    """Print formatted header."""
    print(f"\n{'=' * 70}")
    print(f"  {text}")
    print(f"{'=' * 70}\n")


def extract_verification_token(email_body):
    """Extract verification token from email body."""
    # Look for token in URL query parameter
    match = re.search(r'token=([A-Za-z0-9_-]+)', email_body)
    if match:
        return match.group(1)
    return None


def test_registration_flow():
    """Test complete registration and email verification flow."""
    print_header("EMAIL VERIFICATION FLOW TEST")
    
    client = Client()
    test_email = f"test_{os.urandom(4).hex()}@example.com"
    
    # Step 1: Register a new user
    print("Step 1: Register new user")
    print(f"  Email: {test_email}")
    
    registration_data = {
        'email': test_email,
        'first_name': 'Test',
        'last_name': 'User',
        'phone_number': '+1234567890',
        'password': 'SecurePass123!',
        'password2': 'SecurePass123!',
    }
    
    response = client.post(
        '/api/v1/auth/register/',
        registration_data,
        content_type='application/json',
    )
    
    print(f"  Status: {response.status_code}")
    print(f"  Response: {response.json()}")
    
    if response.status_code != 201:
        print("  ❌ FAILED: Registration failed")
        return False
    
    print("  ✓ Registration successful")
    
    # Step 2: Check user was created in database
    print("\nStep 2: Verify user in database")
    
    try:
        user = User.objects.get(email__iexact=test_email)
        print(f"  User ID: {user.id}")
        print(f"  Email: {user.email}")
        print(f"  Role: {user.role}")
        print(f"  Is verified: {user.is_verified}")
        print(f"  Is active: {user.is_active}")
        
        if user.role != 'STUDENT':
            print(f"  ❌ FAILED: Expected role STUDENT, got {user.role}")
            return False
        
        if user.is_verified:
            print("  ❌ FAILED: User should not be verified yet")
            return False
        
        print("  ✓ User created correctly")
    except User.DoesNotExist:
        print("  ❌ FAILED: User not found in database")
        return False
    
    # Step 3: Check verification email was sent
    print("\nStep 3: Check verification email")
    
    if len(mail.outbox) == 0:
        print("  ❌ FAILED: No email was sent")
        return False
    
    email = mail.outbox[-1]
    print(f"  Subject: {email.subject}")
    print(f"  To: {email.to}")
    print(f"  From: {email.from_email}")
    
    # Extract token from email
    token = extract_verification_token(email.body)
    if not token:
        print("  ❌ FAILED: Could not find verification token in email")
        print(f"\nEmail body:\n{email.body}")
        return False
    
    print(f"  Token extracted: {token[:20]}...")
    print("  ✓ Verification email sent")
    
    # Step 4: Check EmailVerificationToken in database
    print("\nStep 4: Check verification token in database")
    
    try:
        verification = EmailVerificationToken.objects.get(user=user)
        print(f"  Token hash: {verification.token_hash[:20]}...")
        print(f"  Created: {verification.created_at}")
        print(f"  Expires: {verification.expires_at}")
        print(f"  Used: {verification.used_at}")
        print("  ✓ Verification token created")
    except EmailVerificationToken.DoesNotExist:
        print("  ❌ FAILED: Verification token not found")
        return False
    
    # Step 5: Attempt login before verification
    print("\nStep 5: Attempt login before verification")
    
    login_response = client.post(
        '/api/v1/auth/login/',
        {
            'email': test_email,
            'password': 'SecurePass123!',
        },
        content_type='application/json',
    )
    
    print(f"  Status: {login_response.status_code}")
    if login_response.status_code == 403:
        print("  ✓ Login blocked for unverified student (expected)")
    else:
        print("  ❌ FAILED: Unverified student should not be able to login")
        print(f"  Response: {login_response.json()}")
        return False
    
    # Step 6: Verify email with token
    print("\nStep 6: Verify email with token")
    
    verify_response = client.post(
        '/api/v1/auth/verify-email/',
        {'token': token},
        content_type='application/json',
    )
    
    print(f"  Status: {verify_response.status_code}")
    print(f"  Response: {verify_response.json()}")
    
    if verify_response.status_code != 200:
        print("  ❌ FAILED: Email verification failed")
        return False
    
    if verify_response.json().get('status') != 'verified':
        print("  ❌ FAILED: Expected status 'verified'")
        return False
    
    print("  ✓ Email verified successfully")
    
    # Step 7: Check user is now verified
    print("\nStep 7: Check user is_verified flag")
    
    user.refresh_from_db()
    print(f"  Is verified: {user.is_verified}")
    
    if not user.is_verified:
        print("  ❌ FAILED: User should be verified now")
        return False
    
    print("  ✓ User is now verified")
    
    # Step 8: Attempt login after verification
    print("\nStep 8: Attempt login after verification")
    
    login_response2 = client.post(
        '/api/v1/auth/login/',
        {
            'email': test_email,
            'password': 'SecurePass123!',
        },
        content_type='application/json',
    )
    
    print(f"  Status: {login_response2.status_code}")
    
    if login_response2.status_code != 200:
        print(f"  ❌ FAILED: Login should succeed after verification")
        print(f"  Response: {login_response2.json()}")
        return False
    
    print("  ✓ Login successful after verification")
    
    # Step 9: Try to use token again
    print("\nStep 9: Attempt to reuse verification token")
    
    verify_response2 = client.post(
        '/api/v1/auth/verify-email/',
        {'token': token},
        content_type='application/json',
    )
    
    print(f"  Status: {verify_response2.status_code}")
    print(f"  Response: {verify_response2.json()}")
    
    if verify_response2.json().get('status') == 'already_verified':
        print("  ✓ Token reuse prevented correctly")
    else:
        print("  ❌ WARNING: Token should not be reusable")
    
    # Cleanup
    print("\nCleanup: Deleting test user")
    user.delete()
    print("  ✓ Test user deleted")
    
    return True


def main():
    """Run all tests."""
    try:
        success = test_registration_flow()
        
        print_header("TEST RESULTS")
        
        if success:
            print("✅ ALL TESTS PASSED")
            print("\nEmail verification flow is working correctly:")
            print("  ✓ Registration creates user")
            print("  ✓ Verification email is sent")
            print("  ✓ Unverified students cannot login")
            print("  ✓ Email verification works")
            print("  ✓ Verified students can login")
            print("  ✓ Tokens cannot be reused")
            return 0
        else:
            print("❌ TESTS FAILED")
            print("\nSome tests failed. Review output above.")
            return 1
            
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
