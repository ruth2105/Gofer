#!/usr/bin/env python
"""
Automatic superuser creation script for GOFER EXAM platform.
Run this on Render using: python create_superuser_auto.py

This script will:
1. Create a new superuser if none exists
2. Update existing user to superuser if already exists
"""

import os
import sys
import django

# Setup Django environment
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

def create_or_update_superuser():
    """Create or update a superuser account."""
    
    # Superuser details
    email = 'admin@goferexam.com'
    password = 'GxAdmin2024!Secure'  # Change this after first login
    first_name = 'Admin'
    last_name = 'User'
    
    print('=' * 70)
    print('GOFER EXAM - Automatic Superuser Setup')
    print('=' * 70)
    
    # Check if superuser already exists
    if User.objects.filter(email=email).exists():
        print(f'📝 User with email {email} already exists. Updating...')
        user = User.objects.get(email=email)
        
        # Update to superuser
        user.role = 'SUPERADMIN'
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.is_verified = True
        user.first_name = first_name
        user.last_name = last_name
        user.set_password(password)
        user.save()
        
        print(f'✅ Updated {email} to SUPERADMIN!')
    else:
        # Create new superuser
        print(f'🆕 Creating new superuser: {email}')
        
        user = User.objects.create_superuser(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        # Ensure email is verified
        user.is_verified = True
        user.save()
        
        print(f'✅ Superuser created successfully!')
    
    # Display credentials
    print('\n' + '=' * 70)
    print('ADMIN CREDENTIALS')
    print('=' * 70)
    print(f'Email:    {email}')
    print(f'Password: {password}')
    print(f'Role:     {user.role}')
    print(f'Staff:    {user.is_staff}')
    print(f'Super:    {user.is_superuser}')
    print(f'Verified: {user.is_verified}')
    print('=' * 70)
    print('\n⚠️  IMPORTANT: Change the password after first login!')
    print('📍 Admin Panel: https://gofere-api-ruth2105.onrender.com/admin/')
    print('=' * 70)


if __name__ == '__main__':
    try:
        create_or_update_superuser()
    except Exception as e:
        print(f'❌ Error: {e}')
        import traceback
        traceback.print_exc()
        sys.exit(1)
