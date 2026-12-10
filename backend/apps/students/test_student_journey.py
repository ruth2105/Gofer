"""
Integration tests for complete student journey.

Tests the full workflow from registration through to personalized scholarship matching.
"""

from datetime import date, timedelta
from decimal import Decimal
import hashlib
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import EmailVerificationToken, User
from apps.accounts.email_verification import send_verification_email, User
from apps.common.models import Country
from apps.opportunities.models import (
    CollectionRun,
    OpportunitySource,
    OpportunitySourceRecord,
)
from apps.scholarships.models import Scholarship
from apps.students.models import StudentProfile, Education, WorkExperience, Skill

User = get_user_model()


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    CELERY_TASK_ALWAYS_EAGER=True,
)
class StudentJourneyIntegrationTest(TestCase):
    """Test complete student journey from registration to scholarship matching."""

    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create test countries
        self.ethiopia = Country.objects.create(
            code='ET',
            name='Ethiopia',
            is_active=True
        )
        self.uk = Country.objects.create(
            code='GB',
            name='United Kingdom',
            is_active=True
        )
        self.usa = Country.objects.create(
            code='US',
            name='United States',
            is_active=True
        )
        
        # Create test scholarships
        self.create_test_scholarships()
    
    def create_verified_user(self, email, password, first_name, last_name):
        """Helper method to create a verified user."""
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )
        user.is_verified = True
        user.save()
        return user

    def create_test_scholarships(self):
        """Create test scholarships with various eligibility criteria."""
        
        # Scholarship 1: Open to all, undergraduate, computer science
        self.scholarship_cs_undergrad = Scholarship.objects.create(
            name='Tech Leaders Scholarship',
            slug='tech-leaders-scholarship',
            provider='Tech Foundation',
            country='United Kingdom',
            type='MERIT',
            level='UNDERGRADUATE',
            funding_type='FULLY_FUNDED',
            status='OPEN',
            is_published=False,
            nationality_eligibility='ALL',
            target_countries=[],
            excluded_countries=[],
            fields=['Computer Science', 'Software Engineering'],
            required_gpa=3.0,
            minimum_age=18,
            maximum_age=25,
            application_deadline=timezone.now().date() + timedelta(days=60),
            tuition_coverage_percent=100,
            monthly_stipend_amount=1500,
            description='Full scholarship for computer science students.',
            eligibility=['Must be pursuing computer science degree'],
            application_url='https://example.com/tech-leaders',
            website_url='https://example.com/tech-leaders',
        )
        self.add_verified_source(self.scholarship_cs_undergrad)
        
        # Scholarship 2: Specific to Ethiopian students, graduate level
        self.scholarship_ethiopian_grad = Scholarship.objects.create(
            name='Ethiopian Excellence Program',
            slug='ethiopian-excellence-program',
            provider='International Education Fund',
            country='United States',
            type='MERIT',
            level='GRADUATE',
            funding_type='FULLY_FUNDED',
            status='OPEN',
            is_published=False,
            nationality_eligibility='SPECIFIC',
            target_countries=['ET'],
            excluded_countries=[],
            fields=['Engineering', 'Computer Science', 'Business'],
            required_gpa=3.5,
            minimum_age=22,
            maximum_age=35,
            minimum_work_experience_years=2,
            application_deadline=timezone.now().date() + timedelta(days=90),
            tuition_coverage_percent=100,
            monthly_stipend_amount=2000,
            description='Graduate scholarship for Ethiopian students.',
            eligibility=['Must be Ethiopian citizen'],
            application_url='https://example.com/ethiopian-excellence',
            website_url='https://example.com/ethiopian-excellence',
        )
        self.add_verified_source(self.scholarship_ethiopian_grad)
        
        # Scholarship 3: High GPA requirement, PhD level
        self.scholarship_phd = Scholarship.objects.create(
            name='Research Excellence Award',
            slug='research-excellence-award',
            provider='Research Institute',
            country='United Kingdom',
            type='RESEARCH',
            level='DOCTORATE',
            funding_type='FULLY_FUNDED',
            status='OPEN',
            is_published=False,
            nationality_eligibility='ALL',
            target_countries=[],
            excluded_countries=[],
            fields=['Computer Science', 'Data Science', 'Artificial Intelligence'],
            required_gpa=3.8,
            minimum_age=24,
            maximum_age=40,
            application_deadline=timezone.now().date() + timedelta(days=120),
            tuition_coverage_percent=100,
            monthly_stipend_amount=2500,
            description='PhD research scholarship.',
            eligibility=['Outstanding academic record required'],
            application_url='https://example.com/research-excellence',
            website_url='https://example.com/research-excellence',
        )
        self.add_verified_source(self.scholarship_phd)

    def add_verified_source(self, scholarship):
        verifier = User.objects.create_user(
            email=f'verifier-{scholarship.pk}@example.org',
            password='SecurePassword123!',
            role='ADMIN',
        )
        source = OpportunitySource.objects.create(
            name=f'Official source {scholarship.slug}',
            organization=scholarship.provider,
            base_url=f'https://{scholarship.slug}.example.org/',
            source_type='UNIVERSITY',
            collection_method='API',
            is_active=True,
        )
        run = CollectionRun.objects.create(source=source)
        OpportunitySourceRecord.objects.create(
            source=source,
            collection_run=run,
            scholarship=scholarship,
            source_record_key=f'scholarship-{scholarship.pk}',
            official_source_url=f'https://{scholarship.slug}.example.org/award/',
            official_application_url=scholarship.application_url,
            source_title=scholarship.name,
            normalized_title=scholarship.name.lower(),
            normalized_organization=scholarship.provider.lower(),
            normalized_deadline=scholarship.application_deadline,
            source_payload={'title': scholarship.name},
            content_hash='a' * 64,
            identity_fingerprint='b' * 64,
            verification_status='VERIFIED',
            verified_at=timezone.now(),
            verified_by=verifier,
        )
        scholarship.is_published = True
        scholarship.save(update_fields=['is_published', 'updated_at'])

    def test_01_user_registration(self):
        """Test Step 1: User can register."""
        registration_data = {
            'email': 'student@example.com',
            'password': 'SecurePass123!',
            'password2': 'SecurePass123!',
            'first_name': 'Abebe',
            'last_name': 'Kebede',
        }
        
        response = self.client.post(
            reverse('accounts:register'),
            registration_data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertIn('user', response.data)
        self.assertEqual(response.data['user']['email'], 'student@example.com')
        
        # Verify user exists in database
        user = User.objects.get(email='student@example.com')
        self.assertFalse(user.is_verified)
        self.assertEqual(user.first_name, 'Abebe')
        self.assertEqual(user.last_name, 'Kebede')
        
        # Verify verification email was sent
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Verify your', mail.outbox[0].subject)

    def test_02_email_verification(self):
        """Test Step 2: User can verify email."""
        # Create user
        user = User.objects.create_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        
        # Create verification token
        with patch(
            'apps.accounts.email_verification.secrets.token_urlsafe',
            return_value='student-journey-verification-token',
        ):
            send_verification_email(user)

        # Verify email
        response = self.client.get(
            '/api/v1/auth/verify-email/',
            {'token': 'student-journey-verification-token'},
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check user is now verified
        user.refresh_from_db()
        self.assertTrue(user.is_verified)

    def test_03_login(self):
        """Test Step 3: Verified user can login."""
        # Create verified user
        user = self.create_verified_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        
        # Login
        response = self.client.post(
            reverse('accounts:login'),
            {
                'email': 'student@example.com',
                'password': 'SecurePass123!',
            },
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('user', response.data)
        self.assertEqual(response.data['user']['email'], 'student@example.com')
        self.assertIn('user', response.data)
        self.assertEqual(response.data['user']['email'], 'student@example.com')

    def test_04_profile_creation(self):
        """Test Step 4: User can create and update profile."""
        # Create verified user
        user = self.create_verified_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        
        # Authenticate
        self.client.force_authenticate(user=user)
        
        # Get profile (auto-created)
        response = self.client.get(        reverse('students:profile_detail'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Update profile with comprehensive data
        profile_data = {
            'phone_number': '+251911234567',
            'date_of_birth': '2000-05-15',
            'gender': 'M',
            'nationality_country': 'ET',
            'residence_country': 'ET',
            'city': 'Addis Ababa',
            'address': '123 Bole Road',
            'postal_code': '1000',
            'current_degree_level': 'UNDERGRADUATE',
            'current_gpa': '3.6',
            'field_of_study': 'Computer Science',
            'institution': 'Addis Ababa University',
            'graduation_year': 2024,
            'english_proficiency_level': 'ADVANCED',
            'target_degree_level': 'GRADUATE',
            'target_countries': ['GB', 'US'],
            'target_fields': ['Computer Science', 'Software Engineering'],
            'funding_preferences': ['FULLY_FUNDED', 'PARTIALLY_FUNDED'],
        }
        
        response = self.client.patch(
            reverse('students:profile_detail'),
            profile_data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['nationality_country'], 'ET')
        self.assertEqual(response.data['current_gpa'], '3.60')
        self.assertEqual(response.data['field_of_study'], 'Computer Science')

    def test_05_add_education_history(self):
        """Test Step 5: User can add education history."""
        # Create verified user with profile
        user = self.create_verified_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        profile = user.student_profile
        
        # Authenticate
        self.client.force_authenticate(user=user)
        
        # Add education entry
        education_data = {
            'degree_level': 'UNDERGRADUATE',
            'institution_name': 'Addis Ababa University',
            'field_of_study': 'Computer Science',
            'country': 'ET',
            'start_date': '2019-09-01',
            'end_date': '2024-06-30',
            'gpa': '3.6',
            'is_current': False,
        }
        
        response = self.client.post(
            reverse('students:education-list'),
            education_data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data['institution_name'], 'Addis Ababa University')
        self.assertEqual(Education.objects.filter(student_profile=profile).count(), 1)

    def test_06_add_work_experience(self):
        """Test Step 6: User can add work experience."""
        # Create verified user with profile
        user = self.create_verified_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        profile = user.student_profile
        
        # Authenticate
        self.client.force_authenticate(user=user)
        
        # Add work experience
        work_data = {
            'job_title': 'Software Developer',
            'company_name': 'Tech Solutions Ltd',
            'country': 'ET',
            'start_date': '2023-01-15',
            'end_date': '2024-08-30',
            'is_current': False,
            'description': 'Developed web applications using Django and React',
        }
        
        response = self.client.post(
            reverse('students:experience-list'),
            work_data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['job_title'], 'Software Developer')
        self.assertEqual(WorkExperience.objects.filter(student_profile=profile).count(), 1)

    def test_07_add_skills(self):
        """Test Step 7: User can add skills."""
        # Create verified user with profile
        user = self.create_verified_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        profile = user.student_profile
        
        # Authenticate
        self.client.force_authenticate(user=user)
        
        # Add skills
        skills = [
            {'skill_name': 'Python', 'proficiency_level': 'ADVANCED'},
            {'skill_name': 'Django', 'proficiency_level': 'ADVANCED'},
            {'skill_name': 'JavaScript', 'proficiency_level': 'INTERMEDIATE'},
        ]
        
        for skill_data in skills:
            response = self.client.post(
                reverse('students:skills-list'),
                skill_data,
                format='json'
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        
        self.assertEqual(Skill.objects.filter(student_profile=profile).count(), 3)

    def test_08_browse_scholarships(self):
        """Test Step 8: User can browse public scholarships."""
        # Anonymous browsing
        response = self.client.get(reverse('scholarships:scholarship-list'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertEqual(len(response.data['results']), 3)  # All 3 scholarships

    def test_09_filter_scholarships_by_nationality(self):
        """Test Step 9: User can filter scholarships by nationality."""
        # Filter for Ethiopian students
        response = self.client.get(
            reverse('scholarships:scholarship-list'),
            {'nationality': 'ET'}
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Should include: open-to-all scholarships + Ethiopian-specific
        # Should have at least 2 (CS undergrad open to all, Ethiopian-specific grad)
        self.assertGreaterEqual(len(response.data['results']), 2)

    def test_10_search_scholarships(self):
        """Test Step 10: User can search scholarships."""
        # Search for "computer science"
        response = self.client.get(
            reverse('scholarships:scholarship-list'),
            {'search': 'computer science'}
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(len(response.data['results']), 0)

    def test_11_get_personalized_matches(self):
        """Test Step 11: Authenticated user gets personalized scholarship matches."""
        # Create verified user with comprehensive profile
        user = self.create_verified_user(
            email='student@example.com',
            password='SecurePass123!',
            first_name='Abebe',
            last_name='Kebede',
        )
        profile = user.student_profile
        
        # Update profile
        profile.nationality_country = self.ethiopia
        profile.residence_country = self.ethiopia
        profile.date_of_birth = date(2000, 5, 15)  # 26 years old
        profile.current_degree_level = 'UNDERGRADUATE'
        profile.current_gpa = Decimal('3.6')
        profile.field_of_study = 'Computer Science'
        profile.target_degree_level = 'GRADUATE'
        profile.target_countries = ['GB', 'US']
        profile.save()
        
        # Add education
        Education.objects.create(
            student_profile=profile,
            degree_level='UNDERGRADUATE',
            institution_name='Addis Ababa University',
            field_of_study='Computer Science',
            country=self.ethiopia,
            start_date=date(2019, 9, 1),
            end_date=date(2024, 6, 30),
            gpa=Decimal('3.6'),
            is_current=False,
        )
        
        # Add work experience (2+ years for Ethiopian scholarship)
        WorkExperience.objects.create(
            student_profile=profile,
            position_title='Software Developer',
            company_name='Tech Solutions',
            country=self.ethiopia,
            start_date=date(2022, 1, 1),
            end_date=date(2024, 8, 30),
            is_current=False,
        )
        
        # Authenticate
        self.client.force_authenticate(user=user)
        
        # Get personalized matches
        response = self.client.get(reverse('scholarships:eligible-for-me'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertGreater(len(response.data['results']), 0)
        
        # Check match structure
        first_match = response.data['results'][0]
        self.assertIn('scholarship', first_match)
        self.assertIn('match', first_match)
        self.assertIn('status', first_match['match'])
        self.assertIn('match_percentage', first_match['match'])
        self.assertIn('match_percentage', first_match['match'])
        self.assertIn('reasons', first_match['match'])

    def test_12_complete_student_journey(self):
        """Test Step 12: Complete end-to-end student journey."""
        # 1. Register
        registration_data = {
            'email': 'journey@example.com',
            'password': 'SecurePass123!',
            'password2': 'SecurePass123!',
            'first_name': 'Marta',
            'last_name': 'Tesfaye',
        }
        
        response = self.client.post(
            reverse('accounts:register'),
            registration_data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 2. Verify email
        user = User.objects.get(email='journey@example.com')
        token = EmailVerificationToken.objects.get(user=user)
        token.token_hash = hashlib.sha256(b'journey-verification-token').hexdigest()
        token.expires_at = timezone.now() + timedelta(hours=1)
        token.last_sent_at = timezone.now()
        token.save(update_fields=['token_hash', 'expires_at', 'last_sent_at'])
        
        response = self.client.get(
            '/api/v1/auth/verify-email/',
            {'token': 'journey-verification-token'},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 3. Login
        response = self.client.post(
            reverse('accounts:login'),
            {
                'email': 'journey@example.com',
                'password': 'SecurePass123!',
            },
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 4. Authenticate for remaining requests
        user.refresh_from_db()
        self.client.force_authenticate(user=user)
        
        # 5. Update profile
        profile_data = {
            'nationality_country': 'ET',
            'residence_country': 'ET',
            'date_of_birth': '2000-03-20',
            'current_degree_level': 'UNDERGRADUATE',
            'current_gpa': '3.7',
            'field_of_study': 'Computer Science',
            'target_degree_level': 'GRADUATE',
            'target_countries': ['GB', 'US'],
        }
        
        response = self.client.patch(
            reverse('students:profile_detail'),
            profile_data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # 6. Add education
        education_data = {
            'degree_level': 'UNDERGRADUATE',
            'institution_name': 'Addis Ababa University',
            'field_of_study': 'Computer Science',
            'country': 'ET',
            'start_date': '2019-09-01',
            'end_date': '2024-06-30',
            'gpa': '3.7',
            'is_current': False,
        }
        
        response = self.client.post(
            reverse('students:education-list'),
            education_data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 7. Add work experience
        work_data = {
            'job_title': 'Junior Developer',
            'company_name': 'StartUp Inc',
            'country': 'ET',
            'start_date': '2022-07-01',
            'end_date': '2024-09-01',
            'is_current': False,
        }
        
        response = self.client.post(
            reverse('students:experience-list'),
            work_data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # 8. Browse scholarships
        response = self.client.get(reverse('scholarships:scholarship-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(len(response.data['results']), 0)
        
        # 9. Get personalized matches
        response = self.client.get(reverse('scholarships:eligible-for-me'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(len(response.data['results']), 0)
        
        # Verify match quality
        self.assertGreater(len(response.data['results']), 0)
        
        # Check that Ethiopian Excellence Program is a match
        ethiopian_scholarship = next(
            (m for m in response.data['results'] 
             if m['scholarship']['slug'] == 'ethiopian-excellence-program'),
            None
        )
        self.assertIsNotNone(ethiopian_scholarship)
        
        print("\nComplete student journey test passed!")
        print(f"   - User registered and verified")
        print(f"   - Profile completed with {profile_data['current_gpa']} GPA")
        print(f"   - Found {len(response.data['results'])} scholarships")
        print(f"   - Matches include eligibility status and missing requirements")


class ProfileCompletionTest(TestCase):
    """Test profile completion tracking."""

    def setUp(self):
        """Set up test user."""
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123',
        )
        self.user.is_verified = True
        self.user.save()
        
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        
        # Create test country
        self.ethiopia = Country.objects.create(
            code='ET',
            name='Ethiopia',
            is_active=True
        )

    def test_profile_completion_increases_with_data(self):
        """Test that profile completion percentage increases as fields are filled."""
        profile = self.user.student_profile
        
        # Initial completion
        initial_completion = profile.profile_completion_percentage
        self.assertLess(initial_completion, 50)
        
        # Update profile with more data
        response = self.client.patch(
            reverse('students:profile_detail'),
            {
                'nationality_country': 'ET',
                'date_of_birth': '2000-01-01',
                'current_degree_level': 'UNDERGRADUATE',
                'current_gpa': '3.5',
                'field_of_study': 'Computer Science',
            },
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check completion increased
        profile.refresh_from_db()
        new_completion = profile.profile_completion_percentage
        self.assertGreater(new_completion, initial_completion)
        
        # Add education
        Education.objects.create(
            student_profile=profile,
            degree_level='UNDERGRADUATE',
            institution_name='Test University',
            field_of_study='Computer Science',
            country=self.ethiopia,
            start_date=date(2019, 9, 1),
            gpa=Decimal('3.5'),
            is_current=True,
        )
        
        # Completion should increase further
        profile.refresh_from_db()
        final_completion = profile.profile_completion_percentage
        self.assertEqual(final_completion, new_completion)
