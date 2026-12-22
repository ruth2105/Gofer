"""
Custom User model for GOFER EXAM.
Uses email as the primary identifier instead of username.
"""

import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from django.utils import timezone
from django.core.validators import EmailValidator


def normalize_email_address(email):
    """Canonicalize the complete email address for new account operations."""
    return email.strip().lower()


class UserManager(BaseUserManager):
    """Custom manager for User model with email as the unique identifier."""
    
    def create_user(self, email, password=None, **extra_fields):
        """Create and return a regular user with an email and password."""
        if not email:
            raise ValueError('The Email field must be set')
        
        email = normalize_email_address(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, password=None, **extra_fields):
        """Create and return a superuser with an email and password."""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('role', 'SUPERADMIN')
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom User model that uses email instead of username for authentication.
    
    Roles:
    - STUDENT: Regular student user
    - CONSULTANT: Study abroad consultant
    - ADMIN: Platform administrator
    - SUPERADMIN: Full system access
    """
    
    ROLE_CHOICES = [
        ('STUDENT', 'Student'),
        ('CONSULTANT', 'Consultant'),
        ('ADMIN', 'Admin'),
        ('SUPERADMIN', 'Super Admin'),
    ]
    
    # Primary identifier
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Authentication fields
    email = models.EmailField(
        unique=True,
        validators=[EmailValidator()],
        help_text='Email address for authentication'
    )
    
    # User information
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    phone_verified_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the current phone number was verified.',
    )
    
    # Role and permissions
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='STUDENT',
        help_text='User role determines access level and permissions'
    )
    
    # Account status
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_verified = models.BooleanField(
        default=False,
        help_text='Email verification status'
    )
    
    # Timestamps
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Custom manager
    objects = UserManager()
    
    # Use email as the username field
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']
    
    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-date_joined']
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['role']),
            models.Index(fields=['is_active']),
        ]
    
    def __str__(self):
        return self.email
    
    def get_full_name(self):
        """Return the first_name plus the last_name, with a space in between."""
        full_name = f'{self.first_name} {self.last_name}'
        return full_name.strip()
    
    def get_short_name(self):
        """Return the short name for the user."""
        return self.first_name
    
    @property
    def is_student(self):
        """Check if user is a student."""
        return self.role == 'STUDENT'
    
    @property
    def is_consultant(self):
        """Check if user is a consultant."""
        return self.role == 'CONSULTANT'
    
    @property
    def is_admin(self):
        """Check if user is an admin or superadmin."""
        return self.role in ['ADMIN', 'SUPERADMIN']

    @property
    def is_superadmin(self):
        return self.role == 'SUPERADMIN'


class EmailVerificationToken(models.Model):
    """A single active, hashed email-verification token per user."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='email_verification_token',
    )
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    last_sent_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['expires_at']),
        ]

    def __str__(self):
        return f'Email verification for {self.user_id}'


class PhoneVerificationChallenge(models.Model):
    """One active, expiring phone OTP per account; only a password hash is stored."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='phone_verification_challenge',
    )
    phone_number = models.CharField(max_length=20)
    otp_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    last_sent_at = models.DateTimeField()
    send_window_started_at = models.DateTimeField()
    send_count = models.PositiveSmallIntegerField(default=0)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    provider_message_sid = models.CharField(max_length=128, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['expires_at']),
        ]

    def __str__(self):
        return f'Phone verification for {self.user_id}'


class SecurityAuditEvent(models.Model):
    """Append-only record of security-sensitive account changes."""

    action = models.CharField(max_length=64)
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='security_events_performed',
    )
    actor_role = models.CharField(max_length=20, blank=True)
    target = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='security_events_received',
    )
    target_role = models.CharField(max_length=20, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at', 'action']),
            models.Index(fields=['target', '-created_at']),
        ]

    def __str__(self):
        return f'{self.action} at {self.created_at:%Y-%m-%d %H:%M:%S}'

    def delete(self, *args, **kwargs):
        raise ValueError('Security audit events cannot be deleted.')
