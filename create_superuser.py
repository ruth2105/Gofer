#!/usr/bin/env python
"""
Script to create a superuser for GOFER EXAM platform.
Run this on Render using: python create_superuser.py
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

def create_superuser():
    """Create a superuser account."""
    
    # Superuser details
    email = 'admin@goferexam.com'
    password = 'GxAdmin2024!Secure'  # Change this after first login
    first_name = 'Admin'
    last_name = 'User'
    
    # Check if superuser already exists
    if User.objects.filter(email=email).exists():
        print(f'❌ User with email {email} already exists!')
        user = User.objects.get(email=email)
        print(f'   Current role: {user.role}')
        print(f'   Is staff: {user.is_staff}')
        print(f'   Is superuser: {user.is_superuser}')
        print(f'   Is active: {user.is_active}')
        
        # Update existing user to superuser
        response = input('\nUpdate this user to SUPERADMIN? (yes/no): ')
        if response.lower() == 'yes':
            user.role = 'SUPERADMIN'
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True
            user.is_verified = True
            user.set_password(password)
            user.save()
            print(f'✅ Updated {email} to SUPERADMIN!')
            print(f'   Password: {password}')
            return
        else:
            print('Cancelled.')
            return
    
    # Create new superuser
    try:
        user = User.objects.create_superuser(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        # Ensure email is verified
        user.is_verified = True
        user.save()
        
        print('✅ Superuser created successfully!')
        print(f'   Email: {email}')
        print(f'   Password: {password}')
        print(f'   Role: {user.role}')
        print(f'   Is staff: {user.is_staff}')
        print(f'   Is superuser: {user.is_superuser}')
        print(f'   Is verified: {user.is_verified}')
        print('\n⚠️  IMPORTANT: Change the password after first login!')
        print(f'   Admin panel: https://gofere-api-ruth2105.onrender.com/admin/')
        
    except Exception as e:
        print(f'❌ Error creating superuser: {e}')
        sys.exit(1)


if __name__ == '__main__':
    print('=' * 60)
    print('GOFER EXAM - Superuser Creation')
    print('=' * 60)
    create_superuser()
    print('=' * 60)
