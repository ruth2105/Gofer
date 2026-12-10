"""
Signal handlers for student profiles.

Automatically creates StudentProfile when a User with role STUDENT is created.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.accounts.models import User
from .models import StudentProfile
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_student_profile(sender, instance, created, **kwargs):
    """
    Create StudentProfile automatically when a new User with role=STUDENT is created.
    
    This ensures that every student has a profile immediately upon registration,
    preventing RelatedObjectDoesNotExist errors when accessing user.student_profile.
    """
    if created and instance.role == 'STUDENT':
        StudentProfile.objects.get_or_create(user=instance)
        logger.info(
            'StudentProfile auto-created for user_id=%s email=%s',
            instance.pk,
            instance.email,
        )


@receiver(post_save, sender=User)
def save_student_profile(sender, instance, **kwargs):
    """
    Ensure StudentProfile exists when User is saved.
    
    This handles edge cases where a User's role might be changed to STUDENT
    after initial creation.
    """
    if instance.role == 'STUDENT':
        if not hasattr(instance, 'student_profile'):
            StudentProfile.objects.get_or_create(user=instance)
            logger.info(
                'StudentProfile created on save for user_id=%s (role changed to STUDENT)',
                instance.pk,
            )
