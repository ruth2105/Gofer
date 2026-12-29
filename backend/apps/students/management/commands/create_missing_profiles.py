"""
Management command to create StudentProfiles for existing STUDENT users who lack one.

Usage:
    python manage.py create_missing_profiles
    python manage.py create_missing_profiles --dry-run
"""

from django.core.management.base import BaseCommand
from apps.accounts.models import User
from apps.students.models import StudentProfile
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Create StudentProfiles for existing STUDENT users who lack one'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be created without actually creating profiles',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        self.stdout.write(self.style.WARNING('=' * 70))
        self.stdout.write(self.style.WARNING('CREATE MISSING STUDENT PROFILES'))
        self.stdout.write(self.style.WARNING('=' * 70))
        
        if dry_run:
            self.stdout.write(self.style.WARNING('\n🔍 DRY RUN MODE - No changes will be made\n'))
        
        # Find all STUDENT users
        students = User.objects.filter(role='STUDENT')
        total_students = students.count()
        
        self.stdout.write(f'📊 Found {total_students} total STUDENT users\n')
        
        # Find students without profiles
        students_without_profile = []
        
        for user in students:
            try:
                # Try to access profile
                _ = user.student_profile
            except StudentProfile.DoesNotExist:
                students_without_profile.append(user)
        
        missing_count = len(students_without_profile)
        
        if missing_count == 0:
            self.stdout.write(
                self.style.SUCCESS('✅ All STUDENT users already have profiles!')
            )
            self.stdout.write(self.style.WARNING('=' * 70))
            return
        
        self.stdout.write(
            self.style.WARNING(f'⚠️  Found {missing_count} students without profiles:\n')
        )
        
        # Display users without profiles
        for i, user in enumerate(students_without_profile[:10], 1):
            self.stdout.write(
                f'   {i}. {user.email} (ID: {user.id}, joined: {user.date_joined.date()})'
            )
        
        if missing_count > 10:
            self.stdout.write(f'   ... and {missing_count - 10} more\n')
        else:
            self.stdout.write('')
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'\n🔍 DRY RUN: Would create {missing_count} profiles\n'
                )
            )
            self.stdout.write(
                'Run without --dry-run flag to actually create profiles'
            )
            self.stdout.write(self.style.WARNING('=' * 70))
            return
        
        # Confirm before proceeding (if not in script mode)
        if not options.get('no_input', False):
            confirm = input(
                f'\n❓ Create {missing_count} StudentProfile(s)? (yes/no): '
            )
            if confirm.lower() != 'yes':
                self.stdout.write(self.style.WARNING('\n❌ Cancelled.\n'))
                self.stdout.write(self.style.WARNING('=' * 70))
                return
        
        # Create profiles
        self.stdout.write('\n📝 Creating profiles...\n')
        
        created_count = 0
        error_count = 0
        
        for user in students_without_profile:
            try:
                profile, created = StudentProfile.objects.get_or_create(user=user)
                
                if created:
                    created_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'   ✅ Created profile for {user.email}')
                    )
                    logger.info(f'Created StudentProfile for user_id={user.id}')
                else:
                    self.stdout.write(
                        f'   ℹ️  Profile already exists for {user.email} (skipped)'
                    )
            except Exception as e:
                error_count += 1
                self.stdout.write(
                    self.style.ERROR(f'   ❌ Error creating profile for {user.email}: {e}')
                )
                logger.error(
                    f'Failed to create StudentProfile for user_id={user.id}: {e}'
                )
        
        # Summary
        self.stdout.write('\n' + '=' * 70)
        self.stdout.write(self.style.SUCCESS(f'✅ Successfully created: {created_count}'))
        
        if error_count > 0:
            self.stdout.write(self.style.ERROR(f'❌ Errors encountered: {error_count}'))
        
        profiles_count = StudentProfile.objects.count()
        self.stdout.write(f'📊 Total profiles now: {profiles_count}')
        self.stdout.write('=' * 70)
        
        if created_count > 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\n✅ Success! Created {created_count} student profile(s).'
                )
            )
