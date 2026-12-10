"""
Integration tests for consultant workflows.

Tests consultant profile management, directory listing, and consultation booking.
"""

from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.common.models import Country
from apps.consultants.models import ConsultantProfile
from apps.consultations.models import Consultation
from apps.services.models import Service

User = get_user_model()


class ConsultantWorkflowTest(TestCase):
    """Test complete consultant workflows."""

    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create test countries
        self.ethiopia = Country.objects.create(
            code='ET',
            name='Ethiopia',
            is_active=True
        )
        self.usa = Country.objects.create(
            code='US',
            name='United States',
            is_active=True
        )
        
        # Create consultant user
        self.consultant_user = User.objects.create_user(
            email='consultant@example.com',
            password='ConsultPass123!',
            first_name='Sarah',
            last_name='Johnson',
            role='CONSULTANT',
        )
        self.consultant_user.is_verified = True
        self.consultant_user.save()
        
        # Create consultant profile
        self.consultant_profile = ConsultantProfile.objects.create(
            user=self.consultant_user,
            company_name='Study Abroad Experts',
            job_title='Senior Education Consultant',
            years_of_experience=10,
            bio='Specialized in US university admissions with 10+ years experience.',
            specializations=['USA', 'UK', 'Scholarships', 'Graduate Programs'],
            languages=['English', 'Amharic'],
            expertise_countries=['US', 'GB'],
            expertise_fields=['Computer Science', 'Engineering', 'Business'],
            consultation_rate=Decimal('75.00'),
            availability_hours='Mon-Fri 9AM-6PM EST',
            timezone='America/New_York',
            verification_status='VERIFIED',
            is_available=True,
            is_featured=False,
            average_rating=Decimal('4.75'),
        )
        
        # Create student user
        self.student_user = User.objects.create_user(
            email='student@example.com',
            password='StudentPass123!',
            first_name='Abebe',
            last_name='Tesfa',
            role='STUDENT',
        )
        self.student_user.is_verified = True
        self.student_user.save()
        
        # Create admin user
        self.admin_user = User.objects.create_user(
            email='admin@example.com',
            password='AdminPass123!',
            first_name='Admin',
            last_name='User',
            role='ADMIN',
            is_staff=True,
        )
        self.admin_user.is_verified = True
        self.admin_user.save()

    def test_01_consultant_profile_created(self):
        """Test that consultant profile exists and has correct data."""
        self.assertIsNotNone(self.consultant_profile)
        self.assertEqual(self.consultant_profile.user, self.consultant_user)
        self.assertEqual(self.consultant_profile.company_name, 'Study Abroad Experts')
        self.assertTrue(self.consultant_profile.is_verified)
        self.assertTrue(self.consultant_profile.is_available)

    def test_02_student_can_view_consultant_directory(self):
        """Test that students can view verified available consultants."""
        self.client.force_authenticate(user=self.student_user)
        
        # Create additional consultants for testing filtering
        unverified_consultant = User.objects.create_user(
            email='unverified@example.com',
            password='pass',
            first_name='Unverified',
            last_name='Consultant',
            role='CONSULTANT',
        )
        ConsultantProfile.objects.create(
            user=unverified_consultant,
            verification_status='PENDING',  # Not verified
            is_available=True,
        )
        
        unavailable_consultant = User.objects.create_user(
            email='unavailable@example.com',
            password='pass',
            first_name='Unavailable',
            last_name='Consultant',
            role='CONSULTANT',
        )
        ConsultantProfile.objects.create(
            user=unavailable_consultant,
            verification_status='VERIFIED',
            is_available=False,  # Not available
        )
        
        # Get consultant directory
        response = self.client.get(reverse('consultations:consultant-directory'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        consultants = response.data
        if isinstance(consultants, dict):
            consultants = consultants['results']
        
        # Should only see verified AND available consultants
        consultant_names = [c['name'] for c in consultants]
        self.assertIn('Sarah Johnson', consultant_names)
        self.assertNotIn('Unverified Consultant', consultant_names)
        self.assertNotIn('Unavailable Consultant', consultant_names)

    def test_03_student_can_view_consultant_profile(self):
        """Test that students can view individual consultant profiles."""
        self.client.force_authenticate(user=self.student_user)
        
        response = self.client.get(
            reverse('consultations:consultant-profile',
                    kwargs={'pk': self.consultant_user.id})
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['company_name'], 'Study Abroad Experts')
        self.assertEqual(response.data['years_of_experience'], 10)
        self.assertEqual(len(response.data['specializations']), 4)
        self.assertEqual(response.data['consultation_rate'], '75.00')

    def test_04_student_cannot_view_unverified_consultant(self):
        """Test that unverified consultants are not accessible."""
        # Create unverified consultant
        unverified_user = User.objects.create_user(
            email='unverified@example.com',
            password='pass',
            first_name='Unverified',
            last_name='Consultant',
            role='CONSULTANT',
        )
        unverified_profile = ConsultantProfile.objects.create(
            user=unverified_user,
            verification_status='PENDING',
        )
        
        self.client.force_authenticate(user=self.student_user)
        
        response = self.client.get(
            reverse('consultations:consultant-profile',
                    kwargs={'pk': unverified_user.id})
        )
        
        # Should return 404 or empty
        self.assertIn(response.status_code, [status.HTTP_404_NOT_FOUND, status.HTTP_403_FORBIDDEN])

    def test_05_student_can_book_consultation(self):
        """Test that students can book consultations with verified consultants."""
        self.client.force_authenticate(user=self.student_user)
        
        # Booking data
        consultation_date = date.today() + timedelta(days=7)
        booking_data = {
            'consultant': str(self.consultant_user.id),
            'type': 'VIDEO',
            'title': 'Graduate School Application Consultation',
            'description': 'Need help with US university applications',
            'scheduled_date': consultation_date.isoformat(),
            'scheduled_time': '14:00:00',
            'duration_minutes': 60,
            'student_notes': 'Interested in CS programs at top universities',
        }
        
        response = self.client.post(
            reverse('consultations:consultation-list'),
            booking_data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'Graduate School Application Consultation')
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertEqual(response.data['type'], 'VIDEO')
        
        # Verify consultation exists in database
        consultation = Consultation.objects.get(id=response.data['id'])
        self.assertEqual(consultation.student, self.student_user)
        self.assertEqual(consultation.consultant, self.consultant_user)
        self.assertEqual(consultation.status, 'PENDING')

    def test_06_student_can_view_own_consultations(self):
        """Test that students can view their own consultations."""
        # Create consultation
        consultation = Consultation.objects.create(
            student=self.student_user,
            consultant=self.consultant_user,
            type='VIDEO',
            title='Test Consultation',
            scheduled_date=date.today() + timedelta(days=5),
            scheduled_time=time(14, 0),
            duration_minutes=60,
            status='CONFIRMED',
        )
        
        self.client.force_authenticate(user=self.student_user)
        
        response = self.client.get(reverse('consultations:consultation-list'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertGreater(len(response.data['results']), 0)
        
        # Check that the consultation is in the results
        consultation_ids = [c['id'] for c in response.data['results']]
        self.assertIn(str(consultation.id), consultation_ids)

    def test_07_student_cannot_view_others_consultations(self):
        """Test that students cannot view other students' consultations."""
        # Create another student
        other_student = User.objects.create_user(
            email='other@example.com',
            password='pass',
            first_name='Other',
            last_name='Student',
            role='STUDENT',
        )
        
        # Create consultation for other student
        other_consultation = Consultation.objects.create(
            student=other_student,
            consultant=self.consultant_user,
            type='VIDEO',
            title='Other Student Consultation',
            scheduled_date=date.today() + timedelta(days=5),
            scheduled_time=time(10, 0),
            duration_minutes=60,
        )
        
        self.client.force_authenticate(user=self.student_user)
        
        response = self.client.get(reverse('consultations:consultation-list'))
        
        # Should not see other student's consultation
        consultation_titles = [c['title'] for c in response.data['results']]
        self.assertNotIn('Other Student Consultation', consultation_titles)

    def test_08_consultant_can_view_own_consultations(self):
        """Test that consultants can view consultations with their clients."""
        # Create consultation
        Consultation.objects.create(
            student=self.student_user,
            consultant=self.consultant_user,
            type='VIDEO',
            title='My Consultation',
            scheduled_date=date.today() + timedelta(days=3),
            scheduled_time=time(15, 0),
            duration_minutes=60,
            status='CONFIRMED',
        )
        
        self.client.force_authenticate(user=self.consultant_user)
        
        response = self.client.get(reverse('consultations:consultation-list'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(len(response.data['results']), 0)

    def test_09_consultant_can_update_profile(self):
        """Test that consultants can update their own profile."""
        self.client.force_authenticate(user=self.consultant_user)
        
        update_data = {
            'bio': 'Updated bio with more experience details.',
            'consultation_rate': '85.00',
            'availability_hours': 'Mon-Sat 8AM-7PM EST',
        }
        
        response = self.client.patch(
            reverse('consultations:consultant-profile',
                    kwargs={'pk': self.consultant_user.id}),
            update_data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['bio'], 'Updated bio with more experience details.')
        self.assertEqual(response.data['consultation_rate'], '85.00')

    def test_10_consultant_statistics_tracked(self):
        """Test that consultant statistics are properly tracked."""
        # Create multiple consultations
        for i in range(3):
            Consultation.objects.create(
                student=self.student_user,
                consultant=self.consultant_user,
                type='VIDEO',
                title=f'Consultation {i+1}',
                scheduled_date=date.today() - timedelta(days=i+1),
                scheduled_time=time(14, 0),
                duration_minutes=60,
                status='COMPLETED',
            )
        
        # Update statistics
        self.consultant_profile.update_statistics()
        
        self.assertEqual(self.consultant_profile.total_consultations, 3)


class AdminWorkflowTest(TestCase):
    """Test admin workflows for managing scholarships and consultants."""

    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create admin user
        self.admin_user = User.objects.create_user(
            email='admin@goferexam.com',
            password='AdminPass123!',
            first_name='Admin',
            last_name='User',
            role='ADMIN',
            is_staff=True,
            is_superuser=True,
        )
        self.admin_user.is_verified = True
        self.admin_user.save()
        
        # Create regular user
        self.regular_user = User.objects.create_user(
            email='user@example.com',
            password='UserPass123!',
            first_name='Regular',
            last_name='User',
            role='STUDENT',
        )
        self.regular_user.is_verified = True
        self.regular_user.save()
        
        # Create pending consultant for verification testing
        self.pending_consultant = User.objects.create_user(
            email='pending@example.com',
            password='pass',
            first_name='Pending',
            last_name='Consultant',
            role='CONSULTANT',
        )
        self.pending_profile = ConsultantProfile.objects.create(
            user=self.pending_consultant,
            company_name='New Consulting Firm',
            verification_status='PENDING',
            verification_documents=['doc1.pdf', 'doc2.pdf'],
        )

    def test_01_admin_user_has_admin_role(self):
        """Test that admin user has correct role and permissions."""
        self.assertEqual(self.admin_user.role, 'ADMIN')
        self.assertTrue(self.admin_user.is_staff)
        self.assertTrue(self.admin_user.is_active)

    def test_02_admin_can_verify_consultant(self):
        """Test that admin can verify pending consultants."""
        # In production, this would be done through Django admin
        # Here we test the model logic
        
        self.assertEqual(self.pending_profile.verification_status, 'PENDING')
        self.assertFalse(self.pending_profile.is_verified)
        
        # Admin verifies consultant
        self.pending_profile.verification_status = 'VERIFIED'
        self.pending_profile.verified_at = timezone.now()
        self.pending_profile.save()
        
        self.assertEqual(self.pending_profile.verification_status, 'VERIFIED')
        self.assertTrue(self.pending_profile.is_verified)
        self.assertIsNotNone(self.pending_profile.verified_at)

    def test_03_admin_can_reject_consultant(self):
        """Test that admin can reject consultant applications."""
        self.pending_profile.verification_status = 'REJECTED'
        self.pending_profile.save()
        
        self.assertEqual(self.pending_profile.verification_status, 'REJECTED')
        self.assertFalse(self.pending_profile.is_verified)

    def test_04_admin_can_feature_consultant(self):
        """Test that admin can mark consultants as featured."""
        verified_consultant = User.objects.create_user(
            email='verified@example.com',
            password='pass',
            first_name='Verified',
            last_name='Consultant',
            role='CONSULTANT',
        )
        verified_profile = ConsultantProfile.objects.create(
            user=verified_consultant,
            verification_status='VERIFIED',
        )
        
        # Admin features consultant
        verified_profile.is_featured = True
        verified_profile.save()
        
        self.assertTrue(verified_profile.is_featured)

    def test_05_regular_user_not_admin(self):
        """Test that regular users don't have admin privileges."""
        self.assertEqual(self.regular_user.role, 'STUDENT')
        self.assertFalse(self.regular_user.is_staff)
        self.assertFalse(self.regular_user.is_superuser)

    def test_06_admin_access_levels(self):
        """Test different user role access levels."""
        # Admin
        self.assertTrue(self.admin_user.is_staff)
        self.assertEqual(self.admin_user.role, 'ADMIN')
        
        # Student
        self.assertFalse(self.regular_user.is_staff)
        self.assertEqual(self.regular_user.role, 'STUDENT')
        
        # Consultant
        self.assertFalse(self.pending_consultant.is_staff)
        self.assertEqual(self.pending_consultant.role, 'CONSULTANT')

    def test_07_consultant_verification_workflow(self):
        """Test complete consultant verification workflow."""
        # 1. Consultant registers
        new_consultant = User.objects.create_user(
            email='newconsultant@example.com',
            password='pass',
            first_name='New',
            last_name='Consultant',
            role='CONSULTANT',
        )
        
        # 2. Consultant creates profile
        new_profile = ConsultantProfile.objects.create(
            user=new_consultant,
            company_name='Professional Services',
            job_title='Education Consultant',
            years_of_experience=5,
            bio='Experienced consultant',
            verification_status='PENDING',
            verification_documents=['license.pdf', 'certificate.pdf'],
        )
        
        # 3. Profile starts as pending
        self.assertEqual(new_profile.verification_status, 'PENDING')
        self.assertFalse(new_profile.is_verified)
        self.assertFalse(new_profile.is_available)  # Default False
        
        # 4. Admin reviews and verifies
        new_profile.verification_status = 'VERIFIED'
        new_profile.verified_at = timezone.now()
        new_profile.is_available = True
        new_profile.save()
        
        # 5. Consultant is now verified and available
        self.assertTrue(new_profile.is_verified)
        self.assertTrue(new_profile.is_available)
        self.assertIsNotNone(new_profile.verified_at)

    def test_08_consultation_lifecycle(self):
        """Test complete consultation lifecycle."""
        # Create consultant
        consultant = User.objects.create_user(
            email='consultant@example.com',
            password='pass',
            first_name='Active',
            last_name='Consultant',
            role='CONSULTANT',
        )
        ConsultantProfile.objects.create(
            user=consultant,
            verification_status='VERIFIED',
            is_available=True,
        )
        
        # Create student
        student = User.objects.create_user(
            email='student@example.com',
            password='pass',
            first_name='Student',
            last_name='User',
            role='STUDENT',
        )
        
        # 1. Student books consultation
        consultation = Consultation.objects.create(
            student=student,
            consultant=consultant,
            type='VIDEO',
            title='Application Consultation',
            scheduled_date=date.today() + timedelta(days=7),
            scheduled_time=time(14, 0),
            duration_minutes=60,
            status='PENDING',
            student_notes='Need help with applications',
        )
        
        self.assertEqual(consultation.status, 'PENDING')
        self.assertTrue(consultation.is_upcoming)
        
        # 2. Consultant confirms
        consultation.status = 'CONFIRMED'
        consultation.meeting_url = 'https://zoom.us/j/123456789'
        consultation.save()
        
        self.assertEqual(consultation.status, 'CONFIRMED')
        
        # 3. Consultation happens
        consultation.mark_completed()
        
        self.assertEqual(consultation.status, 'COMPLETED')
        self.assertIsNotNone(consultation.completed_at)
        
        # 4. Student provides feedback
        consultation.student_rating = 5
        consultation.student_feedback = 'Very helpful session!'
        consultation.save()
        
        self.assertEqual(consultation.student_rating, 5)
        self.assertIsNotNone(consultation.student_feedback)


class ConsultantProfileCompletionTest(TestCase):
    """Test consultant profile data completeness."""

    def test_complete_profile_has_all_fields(self):
        """Test that a complete consultant profile has all required fields."""
        user = User.objects.create_user(
            email='complete@example.com',
            password='pass',
            first_name='Complete',
            last_name='Consultant',
            role='CONSULTANT',
        )
        
        profile = ConsultantProfile.objects.create(
            user=user,
            company_name='Full Service Consulting',
            job_title='Senior Consultant',
            years_of_experience=8,
            bio='Comprehensive bio with experience and qualifications.',
            specializations=['USA', 'UK', 'Scholarships'],
            languages=['English', 'French'],
            expertise_countries=['US', 'GB', 'FR'],
            expertise_fields=['Engineering', 'Business', 'Medicine'],
            consultation_rate=Decimal('100.00'),
            availability_hours='Mon-Fri 9AM-5PM',
            timezone='America/New_York',
            verification_status='VERIFIED',
            is_available=True,
            website_url='https://consultant.example.com',
            linkedin_url='https://linkedin.com/in/consultant',
        )
        
        # Verify all fields are set
        self.assertIsNotNone(profile.company_name)
        self.assertIsNotNone(profile.job_title)
        self.assertGreater(profile.years_of_experience, 0)
        self.assertIsNotNone(profile.bio)
        self.assertGreater(len(profile.specializations), 0)
        self.assertGreater(len(profile.languages), 0)
        self.assertGreater(len(profile.expertise_countries), 0)
        self.assertGreater(len(profile.expertise_fields), 0)
        self.assertGreater(profile.consultation_rate, 0)
        self.assertTrue(profile.is_verified)
        self.assertTrue(profile.is_available)
