
"""
Serializers for GOFER EXAM student profiles.
"""

from rest_framework import serializers

from apps.common.models import Country
from .models import StudentProfile, Education, WorkExperience, Skill


FUNDING_PREFERENCE_VALUES = {
    'FULLY_FUNDED',
    'PARTIALLY_FUNDED',
    'TUITION_ONLY',
    'STIPEND_ONLY',
}


class ActiveCountryCodeField(serializers.SlugRelatedField):
    """Represent a registered active country using its ISO alpha-2 code."""

    def __init__(self, **kwargs):
        super().__init__(
            slug_field='code',
            queryset=Country.objects.filter(is_active=True),
            allow_null=True,
            required=False,
            **kwargs,
        )


class StudentProfileSerializer(serializers.ModelSerializer):
    """Read and update the authenticated student's profile."""

    nationality_country = ActiveCountryCodeField()
    residence_country = ActiveCountryCodeField()
    institution = serializers.CharField(write_only=True, required=False)
    current_degree_level = serializers.CharField(write_only=True, required=False)
    current_gpa = serializers.DecimalField(
        max_digits=3,
        decimal_places=2,
        write_only=True,
        required=False,
    )
    target_fields = serializers.ListField(
        child=serializers.CharField(),
        write_only=True,
        required=False,
    )

    class Meta:
        model = StudentProfile

        fields = (
            'id',

            # Personal information
            'date_of_birth',
            'gender',
            'nationality',
            'nationality_country',
            'passport_number',
            'institution',
            'current_degree_level',
            'current_gpa',
            'target_fields',

            # Contact information
            'address',
            'city',
            'country',
            'residence_country',
            'postal_code',

            # Emergency contact
            'emergency_contact_name',
            'emergency_contact_phone',
            'emergency_contact_relationship',

            # Educational background
            'current_education_level',
            'school_name',
            'field_of_study',
            'graduation_year',
            'gpa',

            # Study preferences
            'target_countries',
            'target_degree_level',
            'preferred_fields',
            'budget_range',
            'funding_preferences',

            # Test scores
            'english_test_type',
            'english_test_score',
            'gre_score',
            'gmat_score',
            'sat_score',

            # Profile status
            'profile_completed',
            'is_active_applicant',
            'reward_points',

            # Timestamps
            'created_at',
            'updated_at',
        )

        read_only_fields = (
            'id',
            'profile_completed',
            'is_active_applicant',
            'reward_points',
            'created_at',
            'updated_at',
        )

    def validate_target_countries(self, value):
        """
        Normalize and validate target countries
        against the registered country database.
        """

        if not isinstance(value, list):
            raise serializers.ValidationError(
                'Target countries must be a list.'
            )

        normalized_codes = []

        for code in value:
            if not isinstance(code, str) or len(code.strip()) != 2:
                raise serializers.ValidationError(
                    'Each country must use a two-letter ISO country code.'
                )

            normalized_codes.append(code.strip().upper())

        # Remove duplicate country codes while preserving order.
        normalized_codes = list(dict.fromkeys(normalized_codes))

        # Retrieve registered and active country codes.
        active_codes = set(
            Country.objects.filter(
                code__in=normalized_codes,
                is_active=True,
            ).values_list('code', flat=True)
        )

        # Reject unknown or inactive country codes.
        unknown_codes = set(normalized_codes) - active_codes

        if unknown_codes:
            raise serializers.ValidationError(
                'Unknown or inactive country codes: '
                + ', '.join(sorted(unknown_codes))
            )

        return normalized_codes

    def validate_funding_preferences(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError(
                'Funding preferences must be a list.'
            )
        normalized = [item.strip().upper() for item in value if isinstance(item, str)]
        if len(normalized) != len(value) or any(
            item not in FUNDING_PREFERENCE_VALUES
            for item in normalized
        ):
            raise serializers.ValidationError(
                'Funding preferences contain an unsupported value.'
            )
        return list(dict.fromkeys(normalized))

    def update(self, instance, validated_data):
        """
        Update the student profile and recalculate
        profile completion status.
        """

        legacy_aliases = {
            'institution': 'school_name',
            'current_degree_level': 'current_education_level',
            'current_gpa': 'gpa',
            'target_fields': 'preferred_fields',
        }
        for alias, field_name in legacy_aliases.items():
            if alias in validated_data:
                validated_data[field_name] = validated_data.pop(alias)

        country_fields = (
            ('nationality_country', 'nationality'),
            ('residence_country', 'country'),
        )
        for country_field, legacy_field in country_fields:
            if country_field in validated_data:
                country = validated_data[country_field]
                validated_data[legacy_field] = country.name if country else ''
            elif legacy_field in validated_data:
                validated_data[country_field] = None

        for attribute, value in validated_data.items():
            setattr(instance, attribute, value)

        instance.calculate_profile_completion()

        instance.save()

        return instance

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['institution'] = instance.school_name
        data['current_degree_level'] = instance.current_education_level
        data['current_gpa'] = (
            format(instance.gpa, '.2f') if instance.gpa is not None else None
        )
        data['target_fields'] = instance.preferred_fields
        return data


class StudentProfileCompletionSerializer(serializers.Serializer):
    """Serializer for student profile completion information."""

    percentage = serializers.FloatField()

    is_completed = serializers.BooleanField()

    missing_fields = serializers.ListField(
        child=serializers.CharField()
    )


class EducationSerializer(serializers.ModelSerializer):
    """Serializer for student education history."""
    
    country = ActiveCountryCodeField()
    country_name = serializers.CharField(source='country.name', read_only=True)
    degree_level = serializers.CharField()
    
    class Meta:
        model = Education
        fields = (
            'id',
            'institution_name',
            'degree_level',
            'field_of_study',
            'country',
            'country_name',
            'start_date',
            'end_date',
            'is_current',
            'gpa',
            'gpa_scale',
            'achievements',
            'description',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at', 'country_name')

        def validate_degree_level(self, value):
            aliases = {
                'UNDERGRADUATE': 'BACHELOR',
                'GRADUATE': 'MASTER',
                'POSTGRADUATE': 'MASTER',
                'HIGH_SCHOOL': 'ASSOCIATE',
            }
            normalized = value.strip().upper()
            return aliases.get(normalized, normalized)
    
    def validate(self, data):
        """Validate education entry dates."""
        # Get existing values if this is an update
        if self.instance:
            start_date = data.get('start_date', self.instance.start_date)
            end_date = data.get('end_date', self.instance.end_date)
            is_current = data.get('is_current', self.instance.is_current)
        else:
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            is_current = data.get('is_current', False)
        
        if not is_current and not end_date:
            raise serializers.ValidationError(
                "End date is required for completed education."
            )
        
        if is_current and end_date:
            raise serializers.ValidationError(
                "Current education should not have an end date."
            )
        
        if end_date and start_date and end_date < start_date:
            raise serializers.ValidationError(
                "End date cannot be before start date."
            )
        
        return data


class WorkExperienceSerializer(serializers.ModelSerializer):
    """Serializer for student work experience."""
    
    country = ActiveCountryCodeField()
    country_name = serializers.CharField(source='country.name', read_only=True)
    job_title = serializers.CharField(write_only=True, required=False)
    
    class Meta:
        model = WorkExperience
        fields = (
            'id',
            'company_name',
            'position_title',
            'job_title',
            'employment_type',
            'location',
            'country',
            'country_name',
            'start_date',
            'end_date',
            'is_current',
            'description',
            'skills_used',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at', 'country_name')
        extra_kwargs = {
            'position_title': {'required': False},
            'employment_type': {'required': False},
            'description': {'required': False, 'allow_blank': True},
        }

    def create(self, validated_data):
        if 'job_title' in validated_data:
            validated_data['position_title'] = validated_data.pop('job_title')
        validated_data.setdefault('employment_type', 'OTHER')
        validated_data.setdefault('description', '')
        validated_data.setdefault('position_title', '')
        return super().create(validated_data)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['job_title'] = instance.position_title
        return data
    
    def validate(self, data):
        """Validate work experience dates."""
        # Get existing values if this is an update
        if self.instance:
            start_date = data.get('start_date', self.instance.start_date)
            end_date = data.get('end_date', self.instance.end_date)
            is_current = data.get('is_current', self.instance.is_current)
        else:
            start_date = data.get('start_date')
            end_date = data.get('end_date')
            is_current = data.get('is_current', False)
        
        if not is_current and not end_date:
            raise serializers.ValidationError(
                "End date is required for completed work experience."
            )
        
        if is_current and end_date:
            raise serializers.ValidationError(
                "Current position should not have an end date."
            )
        
        if end_date and start_date and end_date < start_date:
            raise serializers.ValidationError(
                "End date cannot be before start date."
            )
        
        return data


class SkillSerializer(serializers.ModelSerializer):
    """Serializer for student skills."""

    skill_name = serializers.CharField(write_only=True, required=False)
    proficiency_level = serializers.CharField(write_only=True, required=False)
    
    class Meta:
        model = Skill
        fields = (
            'id',
            'name',
            'skill_name',
            'category',
            'proficiency',
            'proficiency_level',
            'years_of_experience',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')
        extra_kwargs = {
            'name': {'required': False},
        }

    def create(self, validated_data):
        if 'skill_name' in validated_data:
            validated_data['name'] = validated_data.pop('skill_name')
        if 'proficiency_level' in validated_data:
            validated_data['proficiency'] = validated_data.pop('proficiency_level')
        validated_data.setdefault('category', 'OTHER')
        validated_data.setdefault('proficiency', 'BEGINNER')
        return super().create(validated_data)
    
    def validate_name(self, value):
        """Normalize skill name."""
        return value.strip().title()


class StudentProfileDetailSerializer(StudentProfileSerializer):
    """Extended serializer including education, experience, and skills."""
    
    education_history = EducationSerializer(many=True, read_only=True)
    work_experience = WorkExperienceSerializer(many=True, read_only=True)
    skills = SkillSerializer(many=True, read_only=True)
    
    class Meta(StudentProfileSerializer.Meta):
        fields = StudentProfileSerializer.Meta.fields + (
            'education_history',
            'work_experience',
            'skills',
        )
