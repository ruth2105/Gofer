"""
Django management command to create a superuser for GOFER EXAM.
Usage: python manage.py create_superadmin
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = 'Create a superuser account for GOFER EXAM admin panel'

    def add_arguments(self, parser):
        parser.add_argument(
            '--email',
            type=str,
            default='admin@goferexam.com',
            help='Admin email address (default: admin@goferexam.com)'
        )
        parser.add_argument(
            '--password',
            type=str,
            default='GxAdmin2024!Secure',
            help='Admin password (default: GxAdmin2024!Secure)'
        )
        parser.add_argument(
            '--first-name',
            type=str,
            default='Admin',
            help='Admin first name (default: Admin)'
        )
        parser.add_argument(
            '--last-name',
            type=str,
            default='User',
            help='Admin last name (default: User)'
        )
        parser.add_argument(
            '--update',
            action='store_true',
            help='Update existing user to superadmin if exists'
        )

    def handle(self, *args, **options):
        User = get_user_model()
        
        email = options['email'].strip().lower()
        password = options['password']
        first_name = options['first_name']
        last_name = options['last_name']
        update = options['update']
        
        self.stdout.write('=' * 70)
        self.stdout.write(self.style.WARNING('GOFER EXAM - Superuser Creation'))
        self.stdout.write('=' * 70)
        
        # Check if user exists
        with transaction.atomic():
            if User.objects.filter(email=email).exists():
                user = User.objects.get(email=email)
                
                if update:
                    # Update existing user to superadmin
                    self.stdout.write(
                        self.style.WARNING(f'User {email} already exists. Updating...')
                    )
                    
                    user.role = 'SUPERADMIN'
                    user.is_staff = True
                    user.is_superuser = True
                    user.is_active = True
                    user.is_verified = True
                    user.first_name = first_name
                    user.last_name = last_name
                    user.set_password(password)
                    user.save()
                    
                    self.stdout.write(
                        self.style.SUCCESS(f'✅ Updated {email} to SUPERADMIN!')
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(
                            f'❌ User {email} already exists. '
                            f'Use --update flag to convert to superadmin.'
                        )
                    )
                    self.stdout.write(
                        f'   Current role: {user.role}'
                    )
                    self.stdout.write(
                        f'   Is staff: {user.is_staff}'
                    )
                    self.stdout.write(
                        f'   Is superuser: {user.is_superuser}'
                    )
                    return
            else:
                # Create new superuser
                self.stdout.write(
                    self.style.WARNING(f'Creating new superuser: {email}')
                )
                
                user = User.objects.create_superuser(
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name
                )
                
                # Ensure email is verified
                user.is_verified = True
                user.save()
                
                self.stdout.write(
                    self.style.SUCCESS('✅ Superuser created successfully!')
                )
        
        # Display credentials
        self.stdout.write('\n' + '=' * 70)
        self.stdout.write(self.style.SUCCESS('ADMIN CREDENTIALS'))
        self.stdout.write('=' * 70)
        self.stdout.write(f'Email:     {email}')
        self.stdout.write(f'Password:  {password}')
        self.stdout.write(f'Role:      {user.role}')
        self.stdout.write(f'Staff:     {user.is_staff}')
        self.stdout.write(f'Super:     {user.is_superuser}')
        self.stdout.write(f'Verified:  {user.is_verified}')
        self.stdout.write('=' * 70)
        self.stdout.write(
            self.style.WARNING('\n⚠️  IMPORTANT: Change the password after first login!')
        )
        self.stdout.write('📍 Admin Panel: https://gofere-api-ruth2105.onrender.com/admin/')
        self.stdout.write('=' * 70)
