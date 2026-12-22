
"""
Scholarship model for GOFER EXAM.
Supports global scholarship listings and nationality-based eligibility.
"""

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.utils.text import slugify


class Scholarship(models.Model):
    """Scholarship listings with global eligibility support."""

    TYPE_CHOICES = [
        ('UNKNOWN', 'Unknown'),
        ('FULL', 'Full Scholarship'),
        ('PARTIAL', 'Partial Scholarship'),
        ('MERIT', 'Merit-Based'),
        ('NEED', 'Need-Based'),
        ('RESEARCH', 'Research Grant'),
        ('ATHLETIC', 'Athletic Scholarship'),
    ]

    LEVEL_CHOICES = [
        ('UNKNOWN', 'Unknown'),
        ('UNDERGRADUATE', 'Undergraduate'),
        ('GRADUATE', 'Graduate'),
        ('POSTGRADUATE', 'Postgraduate'),
        ('DOCTORATE', 'Doctorate'),
        ('POSTDOCTORAL', 'Postdoctoral'),
        ('RESEARCH', 'Research'),
        ('EXCHANGE', 'Exchange'),
        ('SHORT_COURSE', 'Short course or training'),
        ('SUMMER_SCHOOL', 'Summer school'),
        ('WINTER_SCHOOL', 'Winter school'),
        ('FELLOWSHIP', 'Fellowship'),
        ('ALL', 'All Levels'),
    ]

    PROGRAM_TYPE_CHOICES = [
        ('UNKNOWN', 'Unknown'),
        ('GENERAL', 'General scholarship'),
        ('RESEARCH', 'Research scholarship'),
        ('EXCHANGE', 'Exchange program'),
        ('SHORT_COURSE', 'Short course or training'),
        ('SUMMER_SCHOOL', 'Summer school'),
        ('WINTER_SCHOOL', 'Winter school'),
        ('FELLOWSHIP', 'Fellowship'),
        ('FIELD_SPECIFIC', 'Field-specific scholarship'),
    ]

    PROVIDER_TYPE_CHOICES = [
        ('UNKNOWN', 'Unknown'),
        ('GOVERNMENT', 'Government'),
        ('UNIVERSITY', 'University'),
        ('INTERNATIONAL_ORGANIZATION', 'International organization'),
        ('FOUNDATION', 'Foundation or nonprofit'),
        ('PRIVATE_COMPANY', 'Private company'),
        ('RESEARCH_INSTITUTE', 'Research institution'),
        ('EMBASSY', 'Embassy or bilateral program'),
    ]

    FUNDING_TYPE_CHOICES = [
        ('UNKNOWN', 'Unknown'),
        ('FULLY_FUNDED', 'Fully funded'),
        ('PARTIALLY_FUNDED', 'Partially funded'),
        ('TUITION_ONLY', 'Tuition support'),
        ('STIPEND_ONLY', 'Stipend support'),
        ('OTHER', 'Other funding'),
    ]

    STATUS_CHOICES = [
        ('UNKNOWN', 'Unknown'),
        ('OPEN', 'Open for Applications'),
        ('UPCOMING', 'Upcoming'),
        ('CLOSED', 'Closed'),
        ('EXPIRED', 'Expired'),
        ('ARCHIVED', 'Archived'),
    ]

    NATIONALITY_ELIGIBILITY_CHOICES = [
        ('ALL', 'All Nationalities'),
        ('SPECIFIC', 'Specific Nationalities'),
        ('NOT_CONFIRMED', 'Eligibility Not Confirmed'),
    ]

    RESIDENCE_ELIGIBILITY_CHOICES = [
        ('ALL', 'All Countries of Residence'),
        ('SPECIFIC', 'Specific Countries of Residence'),
        ('NOT_CONFIRMED', 'Residence Eligibility Not Confirmed'),
    ]

    # Primary key
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # Basic Information
    name = models.CharField(max_length=300)
    slug = models.SlugField(max_length=350, unique=True, blank=True)
    description = models.TextField(blank=True)
    short_description = models.CharField(max_length=500, blank=True)

    # Organization and destination
    provider = models.CharField(
        max_length=200,
        help_text='University, government, or organization offering the scholarship',
    )
    provider_logo = models.ImageField(
        upload_to='scholarships/providers/',
        null=True,
        blank=True,
    )
    country = models.CharField(max_length=100, blank=True)

    country_reference = models.ForeignKey(
        'common.Country',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hosted_scholarships',
        help_text='Structured country reference for the scholarship destination.',
    )

    # Scholarship Details
    type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default='UNKNOWN',
    )
    level = models.CharField(
        max_length=20,
        choices=LEVEL_CHOICES,
        default='UNKNOWN',
    )
    program_type = models.CharField(
        max_length=20,
        choices=PROGRAM_TYPE_CHOICES,
        default='UNKNOWN',
    )
    provider_type = models.CharField(
        max_length=30,
        choices=PROVIDER_TYPE_CHOICES,
        default='UNKNOWN',
    )
    funding_type = models.CharField(
        max_length=20,
        choices=FUNDING_TYPE_CHOICES,
        default='UNKNOWN',
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0'))],
        help_text='Scholarship amount in USD',
    )
    amount_type = models.CharField(
        max_length=50,
        blank=True,
        default='',
        help_text='E.g., Full Tuition, $50,000/year, 100% Coverage',
    )
    tuition_coverage_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal('0')),
            MaxValueValidator(Decimal('100')),
        ],
    )
    monthly_stipend_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0'))],
    )
    stipend_currency = models.CharField(max_length=3, blank=True)
    accommodation_provided = models.BooleanField(null=True, blank=True)
    travel_support = models.BooleanField(null=True, blank=True)
    health_insurance = models.BooleanField(null=True, blank=True)
    application_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0'))],
    )
    application_fee_currency = models.CharField(max_length=3, blank=True)

    # Eligibility
    eligibility = models.JSONField(
        default=list,
        null=True,
        blank=True,
        help_text='List of eligibility criteria',
    )
    required_gpa = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal('0.0')),
            MaxValueValidator(Decimal('4.0')),
        ],
    )
    minimum_work_experience_years = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )
    minimum_age = models.PositiveSmallIntegerField(null=True, blank=True)
    maximum_age = models.PositiveSmallIntegerField(null=True, blank=True)
    required_english_tests = models.JSONField(null=True, blank=True)
    english_score_requirements = models.JSONField(null=True, blank=True)

    # Fields of Study
    fields = models.JSONField(
        default=list,
        null=True,
        blank=True,
        help_text='List of eligible fields of study',
    )
    required_skills = models.JSONField(null=True, blank=True)

    # Applicant nationality eligibility
    target_countries = models.JSONField(
        default=list,
        blank=True,
        help_text='ISO alpha-2 nationality codes eligible to apply.',
    )

    nationality_eligibility = models.CharField(
        max_length=20,
        choices=NATIONALITY_ELIGIBILITY_CHOICES,
        default='NOT_CONFIRMED',
        help_text='Whether applicant nationality eligibility is confirmed.',
    )

    excluded_countries = models.JSONField(
        default=list,
        blank=True,
        help_text='ISO alpha-2 nationality codes explicitly excluded.',
    )
    residence_eligibility = models.CharField(
        max_length=20,
        choices=RESIDENCE_ELIGIBILITY_CHOICES,
        default='NOT_CONFIRMED',
    )
    eligible_residence_countries = models.JSONField(default=list, blank=True)
    excluded_residence_countries = models.JSONField(default=list, blank=True)

    # Application Details
    application_open_date = models.DateField(null=True, blank=True)
    application_deadline = models.DateField(
        null=True,
        blank=True,
    )
    study_start_date = models.DateField(null=True, blank=True)
    duration = models.CharField(max_length=100, blank=True)
    application_url = models.URLField(blank=True)
    documents_required = models.JSONField(
        default=list,
        null=True,
        blank=True,
        help_text='List of required documents',
    )

    # Status and Features
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='OPEN',
    )
    is_published = models.BooleanField(
        default=False,
        help_text='Only published scholarships are visible through the public API.',
    )
    is_featured = models.BooleanField(default=False)
    is_popular = models.BooleanField(default=False)

    # Additional Information
    benefits = models.JSONField(
        default=list,
        null=True,
        blank=True,
        help_text='List of scholarship benefits beyond tuition',
    )
    website_url = models.URLField(blank=True)
    contact_email = models.EmailField(blank=True)

    # Statistics and Tracking
    view_count = models.IntegerField(default=0)
    application_count = models.IntegerField(default=0)
    success_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0.00,
        validators=[
            MinValueValidator(Decimal('0')),
            MaxValueValidator(Decimal('100')),
        ],
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'scholarships'
        verbose_name = 'Scholarship'
        verbose_name_plural = 'Scholarships'
        ordering = [
            '-is_featured',
            '-is_popular',
            'application_deadline',
            '-created_at',
        ]
        indexes = [
            models.Index(fields=['country']),
            models.Index(fields=['country_reference']),
            models.Index(fields=['type']),
            models.Index(fields=['level']),
            models.Index(fields=['status']),
            models.Index(fields=['is_featured']),
            models.Index(fields=['application_deadline']),
            models.Index(fields=['slug']),
            models.Index(fields=['nationality_eligibility']),
            models.Index(fields=['residence_eligibility']),
        ]

    def __str__(self):
        return f"{self.name} - {self.provider}"

    def source_records_are_verified(self):
        """Return whether at least one linked source is verified and all are valid."""
        if not self.pk:
            return False

        valid_records = self.source_records.filter(
            verification_status='VERIFIED',
            source_status='AVAILABLE',
            verified_at__isnull=False,
            verified_by__role__in=('ADMIN', 'SUPERADMIN'),
            source__is_active=True,
            normalized_deadline=self.application_deadline,
        ).filter(
            models.Q(normalized_deadline__isnull=True)
            | models.Q(normalized_deadline__gte=timezone.localdate())
        )
        if self.application_url:
            valid_records = valid_records.filter(
                official_application_url=self.application_url,
            )
        elif self.website_url:
            valid_records = valid_records.filter(
                official_source_url=self.website_url,
            )
        return valid_records.exists() and not self.source_records.exclude(
            pk__in=valid_records.values('pk')
        ).exists()

    def clean(self):
        super().clean()

        for field_name in (
            'eligible_residence_countries',
            'excluded_residence_countries',
        ):
            codes = getattr(self, field_name)
            if not isinstance(codes, list) or any(
                not isinstance(code, str)
                or len(code.strip()) != 2
                or not code.strip().isalpha()
                for code in codes
            ):
                raise ValidationError({
                    field_name: 'Residence country codes must be ISO alpha-2 strings.'
                })

        if (
            self.residence_eligibility == 'SPECIFIC'
            and not self.eligible_residence_countries
        ):
            raise ValidationError({
                'eligible_residence_countries': (
                    'At least one country is required for specific residence eligibility.'
                )
            })

        residence_conflicts = (
            set(self.eligible_residence_countries or [])
            & set(self.excluded_residence_countries or [])
        )
        if residence_conflicts:
            raise ValidationError({
                'excluded_residence_countries': (
                    'A residence country cannot be both eligible and excluded.'
                )
            })

        if self.is_published:
            if self.status not in ('OPEN', 'UPCOMING'):
                raise ValidationError({
                    'status': 'Only open or upcoming scholarships can be published.'
                })

            if self.application_deadline is None:
                raise ValidationError({
                    'application_deadline': (
                        'An application deadline is required to publish a scholarship.'
                    )
                })

            if self.application_deadline < timezone.localdate():
                raise ValidationError({
                    'application_deadline': 'Expired scholarships cannot be published.'
                })

            if not (self.application_url or self.website_url):
                raise ValidationError({
                    'application_url': (
                        'A published scholarship must include an official application '
                        'or provider website.'
                    )
                })

            if not self.source_records_are_verified():
                raise ValidationError({
                    'is_published': (
                        'A scholarship needs currently verified, available official '
                        'source evidence before publication.'
                    )
                })

    def save(self, *args, **kwargs):
        """Auto-generate slug and publication timestamp when needed."""
        from apps.opportunities.models import normalize_url

        self.application_url = normalize_url(self.application_url)
        self.website_url = normalize_url(self.website_url)

        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            while Scholarship.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug

        if self.is_published and not self.published_at:
            from django.utils import timezone
            self.published_at = timezone.now()

        if self.is_published:
            self.clean()

        super().save(*args, **kwargs)

    @property
    def is_open(self):
        """Check whether scholarship status is open."""
        return (
            self.status == 'OPEN'
            and self.application_deadline is not None
            and self.application_deadline >= timezone.localdate()
        )

    @property
    def days_until_deadline(self):
        """Calculate days remaining until deadline."""
        from datetime import date

        if self.application_deadline:
            return (self.application_deadline - date.today()).days

        return None

    def increment_view_count(self):
        """Increment view counter."""
        self.view_count += 1
        self.save(update_fields=['view_count'])
