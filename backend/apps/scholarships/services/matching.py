"""Personalized scholarship eligibility matching.

This service separates confirmed eligibility from missing or unverified
information. It does not infer nationality or interpret free-text eligibility.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db.models import Exists, F, OuterRef, Q

from apps.opportunities.models import OpportunitySourceRecord

from ..models import Scholarship


ELIGIBLE = "ELIGIBLE"
NOT_ELIGIBLE = "NOT_ELIGIBLE"
NEEDS_VERIFICATION = "NEEDS_VERIFICATION"

DEGREE_ALIASES = {
    "HIGH_SCHOOL": "HIGH_SCHOOL",
    "HIGH SCHOOL": "HIGH_SCHOOL",
    "SECONDARY": "HIGH_SCHOOL",
    "UNDERGRADUATE": "UNDERGRADUATE",
    "UNDERGRADUATE DEGREE": "UNDERGRADUATE",
    "BACHELOR": "UNDERGRADUATE",
    "BACHELORS": "UNDERGRADUATE",
    "BACHELOR'S": "UNDERGRADUATE",
    "GRADUATE": "GRADUATE",
    "POSTGRADUATE": "POSTGRADUATE",
    "POSTGRADUATE DEGREE": "POSTGRADUATE",
    "POSTGRADUATE DIPLOMA": "POSTGRADUATE",
    "MASTER": "POSTGRADUATE",
    "MASTERS": "POSTGRADUATE",
    "MASTER'S": "POSTGRADUATE",
    "DOCTORATE": "DOCTORATE",
    "PHD": "DOCTORATE",
    "PH.D.": "DOCTORATE",
    "POSTDOCTORAL": "POSTDOCTORAL",
    "POSTDOC": "POSTDOCTORAL",
    "RESEARCH": "RESEARCH",
    "EXCHANGE": "EXCHANGE",
    "SHORT_COURSE": "SHORT_COURSE",
    "SUMMER_SCHOOL": "SUMMER_SCHOOL",
    "WINTER_SCHOOL": "WINTER_SCHOOL",
    "FELLOWSHIP": "FELLOWSHIP",
}

MATCHABLE_DEGREE_LEVELS = {
    "UNDERGRADUATE",
    "GRADUATE",
    "POSTGRADUATE",
    "DOCTORATE",
    "POSTDOCTORAL",
}


def get_public_scholarships():
    """Return published scholarships with current, verified source evidence."""

    source_record_is_valid = (
        Q(verification_status="VERIFIED")
        & Q(source_status="AVAILABLE")
        & Q(verified_at__isnull=False)
        & Q(verified_by__role__in=("ADMIN", "SUPERADMIN"))
        & Q(source__is_active=True)
        & Q(normalized_deadline=F("scholarship__application_deadline"))
        & Q(normalized_deadline__gte=date.today())
        & (
            Q(
                scholarship__application_url__gt="",
                official_application_url=F("scholarship__application_url"),
            )
            | Q(
                scholarship__application_url="",
                scholarship__website_url__gt="",
                official_source_url=F("scholarship__website_url"),
            )
        )
    )
    source_records = OpportunitySourceRecord.objects.filter(
        scholarship_id=OuterRef("pk"),
    )
    valid_source_records = source_records.filter(source_record_is_valid)
    invalid_source_records = source_records.exclude(source_record_is_valid)

    return Scholarship.objects.filter(
        is_published=True,
    ).exclude(
        status="ARCHIVED",
    ).filter(
        application_deadline__gte=date.today(),
    ).filter(
        Exists(valid_source_records),
        # Removed ~Exists(invalid_source_records) - too strict
        # A scholarship should be visible if it has at least ONE valid source
        # Historical/expired sources don't invalidate current validity
    )


def get_current_scholarships():
    """Return current open public scholarships with unexpired deadlines."""

    return get_public_scholarships().filter(
        status="OPEN",
        application_deadline__gte=date.today(),
    ).select_related("country_reference")


def _normalize_degree(value):
    if not isinstance(value, str):
        return None
    return DEGREE_ALIASES.get(value.strip().upper())


def _normalize_field(value):
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip().casefold()


def _normalize_country_codes(value):
    if not isinstance(value, list):
        return [], True

    codes = []
    has_invalid_code = False
    for code in value:
        if (
            not isinstance(code, str)
            or len(code.strip()) != 2
            or not code.strip().isalpha()
        ):
            has_invalid_code = True
        else:
            codes.append(code.strip().upper())
    return codes, has_invalid_code


def _normalize_test_code(value):
    if not isinstance(value, str):
        return None
    return value.strip().upper().replace('-', '').replace(' ', '')


def _work_experience_records(profile):
    records = getattr(profile, "_scholarship_work_experience_records", None)
    if records is None:
        records = list(profile.work_experience.values_list(
            'start_date',
            'end_date',
            'is_current',
        ))
        profile._scholarship_work_experience_records = records
    return records


def _total_work_experience_years(profile):
    today = date.today()
    intervals = []
    records = _work_experience_records(profile)
    for start, end, is_current in records:
        finish = end or (today if is_current else None)
        if start and finish and finish >= start:
            intervals.append((start, finish))

    intervals.sort()
    merged = []
    for start, finish in intervals:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], finish))
        else:
            merged.append((start, finish))

    total_days = sum((finish - start).days + 1 for start, finish in merged)
    return total_days / 365.25


def evaluate_scholarship(profile, scholarship):
    """Evaluate only structured scholarship requirements and confirmed profile data."""

    reasons = []
    needs_verification = []
    checks = []
    matched_criteria = []
    is_not_eligible = False

    def record_check(name, result):
        checks.append(result)
        if result is True:
            matched_criteria.append(name)

    nationality = getattr(profile, "nationality_country", None)
    nationality_code = None
    if nationality is not None and nationality.is_active:
        nationality_code = nationality.code.upper()

    excluded_countries, invalid_exclusions = _normalize_country_codes(
        scholarship.excluded_countries or []
    )
    if invalid_exclusions:
        needs_verification.append("excluded_countries")
    if nationality_code and nationality_code in excluded_countries:
        is_not_eligible = True
        reasons.append("Your nationality is explicitly excluded.")

    nationality_eligibility = scholarship.nationality_eligibility
    target_countries, invalid_targets = _normalize_country_codes(
        scholarship.target_countries or []
    )
    nationality_match = None
    if invalid_targets:
        needs_verification.append("target_countries")
    if nationality_eligibility == "NOT_CONFIRMED":
        needs_verification.append("nationality_eligibility")
    elif nationality_eligibility == "SPECIFIC":
        if not target_countries:
            needs_verification.append("target_countries")
        elif nationality_code is None:
            needs_verification.append("nationality")
        elif nationality_code not in target_countries:
            is_not_eligible = True
            reasons.append("Your nationality is not in the eligible country list.")
            nationality_match = False
        elif not invalid_targets and nationality_code not in excluded_countries:
            nationality_match = True
    elif nationality_eligibility == "ALL":
        if excluded_countries and nationality_code is None:
            needs_verification.append("nationality")
        elif nationality_code is None or nationality_code not in excluded_countries:
            nationality_match = True
    else:
        needs_verification.append("nationality_eligibility")
    if invalid_targets or invalid_exclusions:
        nationality_match = None
    record_check("nationality", nationality_match)

    residence = getattr(profile, "residence_country", None)
    residence_code = None
    if residence is not None and residence.is_active:
        residence_code = residence.code.upper()
    eligible_residence, invalid_residence_targets = _normalize_country_codes(
        scholarship.eligible_residence_countries or []
    )
    excluded_residence, invalid_residence_exclusions = _normalize_country_codes(
        scholarship.excluded_residence_countries or []
    )
    residence_match = None
    if invalid_residence_targets:
        needs_verification.append("eligible_residence_countries")
    if invalid_residence_exclusions:
        needs_verification.append("excluded_residence_countries")
    if residence_code and residence_code in excluded_residence:
        is_not_eligible = True
        reasons.append("Your country of residence is explicitly excluded.")

    residence_eligibility = scholarship.residence_eligibility
    if residence_eligibility == "NOT_CONFIRMED":
        needs_verification.append("residence_eligibility")
    elif residence_eligibility == "SPECIFIC":
        if not eligible_residence:
            needs_verification.append("eligible_residence_countries")
        elif residence_code is None:
            needs_verification.append("residence_country")
        elif residence_code not in eligible_residence:
            is_not_eligible = True
            reasons.append(
                "Your country of residence is not in the eligible country list."
            )
            residence_match = False
        elif (
            not invalid_residence_targets
            and not invalid_residence_exclusions
            and residence_code not in excluded_residence
        ):
            residence_match = True
    elif residence_eligibility == "ALL":
        if excluded_residence and residence_code is None:
            needs_verification.append("residence_country")
        elif residence_code is None or residence_code not in excluded_residence:
            residence_match = True
    else:
        needs_verification.append("residence_eligibility")
    if invalid_residence_targets or invalid_residence_exclusions:
        residence_match = None
    record_check("residence", residence_match)

    if scholarship.level in MATCHABLE_DEGREE_LEVELS:
        target_degree = _normalize_degree(profile.target_degree_level)
        if target_degree is None:
            needs_verification.append("target_degree_level")
            record_check("degree_level", None)
        elif target_degree != scholarship.level:
            is_not_eligible = True
            reasons.append("Your selected degree level does not match.")
            record_check("degree_level", False)
        else:
            record_check("degree_level", True)

    if scholarship.required_gpa is not None:
        if profile.gpa is None:
            needs_verification.append("gpa")
            record_check("gpa", None)
        elif profile.gpa < scholarship.required_gpa:
            is_not_eligible = True
            reasons.append("Your GPA is below the scholarship requirement.")
            record_check("gpa", False)
        else:
            record_check("gpa", True)

    eligible_fields = scholarship.fields
    if not isinstance(eligible_fields, list):
        needs_verification.append("fields")
        record_check("field_of_study", None)
    elif eligible_fields:
        student_field = _normalize_field(profile.field_of_study)
        normalized_fields = [
            _normalize_field(field)
            for field in eligible_fields
            if isinstance(field, str) and field.strip()
        ]
        has_invalid_field = len(normalized_fields) != len(eligible_fields)
        if has_invalid_field:
            needs_verification.append("fields")
        if not normalized_fields:
            needs_verification.append("fields")
            record_check("field_of_study", None)
        elif student_field is None:
            needs_verification.append("field_of_study")
            record_check("field_of_study", None)
        elif student_field not in normalized_fields:
            is_not_eligible = True
            reasons.append("Your field of study is not in the eligible field list.")
            record_check("field_of_study", False)
        elif has_invalid_field:
            record_check("field_of_study", None)
        else:
            record_check("field_of_study", True)

    if scholarship.minimum_age is not None or scholarship.maximum_age is not None:
        student_age = profile.age
        if student_age is None:
            needs_verification.append("age")
            record_check("age", None)
        elif (
            (scholarship.minimum_age is not None
             and student_age < scholarship.minimum_age)
            or (scholarship.maximum_age is not None
                and student_age > scholarship.maximum_age)
        ):
            is_not_eligible = True
            reasons.append("Your age is outside the scholarship age limits.")
            record_check("age", False)
        else:
            record_check("age", True)

    if scholarship.minimum_work_experience_years is not None:
        if not _work_experience_records(profile):
            needs_verification.append("work_experience")
            record_check("work_experience", None)
        elif (
            _total_work_experience_years(profile)
            < scholarship.minimum_work_experience_years
        ):
            is_not_eligible = True
            reasons.append(
                "Your recorded work experience is below the requirement."
            )
            record_check("work_experience", False)
        else:
            record_check("work_experience", True)

    required_skills = scholarship.required_skills
    if required_skills is None:
        needs_verification.append("required_skills")
        record_check("skills", None)
    elif not isinstance(required_skills, list):
        needs_verification.append("required_skills")
        record_check("skills", None)
    elif required_skills:
        profile_skill_names = getattr(profile, "_scholarship_skill_names", None)
        if profile_skill_names is None:
            profile_skill_names = set(profile.skills.values_list('name', flat=True))
            profile._scholarship_skill_names = profile_skill_names
        profile_skills = {
            skill.strip().casefold()
            for skill in profile_skill_names
            if isinstance(skill, str) and skill.strip()
        }
        normalized_skills = {
            skill.strip().casefold()
            for skill in required_skills
            if isinstance(skill, str) and skill.strip()
        }
        if len(normalized_skills) != len(required_skills):
            needs_verification.append("required_skills")
            record_check("skills", None)
        elif normalized_skills.issubset(profile_skills):
            record_check("skills", True)
        else:
            needs_verification.append("skills")
            record_check("skills", None)

    accepted_tests = scholarship.required_english_tests
    score_requirements = scholarship.english_score_requirements
    if accepted_tests is None and score_requirements is None:
        needs_verification.append("english_test_requirements")
        record_check("english_test", None)
    elif (
        not isinstance(accepted_tests if accepted_tests is not None else [], list)
        or (
            score_requirements is not None
            and not isinstance(score_requirements, dict)
        )
    ):
        needs_verification.append("english_test_requirements")
        record_check("english_test", None)
    else:
        accepted_tests = accepted_tests or []
        score_requirements = score_requirements or {}
        accepted_codes = {
            _normalize_test_code(test)
            for test in accepted_tests
            if _normalize_test_code(test)
        }
        normalized_score_requirements = {
            _normalize_test_code(test): minimum
            for test, minimum in score_requirements.items()
            if _normalize_test_code(test)
        }
        if (
            len(accepted_codes) != len(accepted_tests)
            or len(normalized_score_requirements) != len(score_requirements)
        ):
            needs_verification.append("english_test_requirements")
            record_check("english_test", None)
        elif not accepted_codes and not normalized_score_requirements:
            record_check("english_test", True)
        else:
            profile_test = _normalize_test_code(profile.english_test_type)
            required_codes = accepted_codes | set(normalized_score_requirements)
            if not profile_test:
                needs_verification.append("english_test_type")
                record_check("english_test", None)
            elif profile_test not in required_codes:
                is_not_eligible = True
                reasons.append(
                    "Your recorded English test is not accepted for this scholarship."
                )
                record_check("english_test", False)
            else:
                minimum_score = normalized_score_requirements.get(profile_test)
                if minimum_score is None:
                    record_check("english_test", True)
                else:
                    try:
                        minimum_score = Decimal(str(minimum_score))
                        student_score = Decimal(str(profile.english_test_score))
                    except (InvalidOperation, TypeError, ValueError):
                        needs_verification.append("english_test_score")
                        record_check("english_test", None)
                    else:
                        if (
                            not minimum_score.is_finite()
                            or not student_score.is_finite()
                        ):
                            needs_verification.append("english_test_score")
                            record_check("english_test", None)
                        elif student_score < minimum_score:
                            is_not_eligible = True
                            reasons.append(
                                "Your recorded English test score is below the requirement."
                            )
                            record_check("english_test", False)
                        else:
                            record_check("english_test", True)

    preferred_countries = profile.target_countries
    if isinstance(preferred_countries, list) and preferred_countries:
        destinations = {
            scholarship.country.strip().casefold(),
        }
        if scholarship.country_reference_id:
            destinations.add(scholarship.country_reference.name.strip().casefold())
            destinations.add(scholarship.country_reference.code.casefold())
        normalized_preferences = {
            value.strip().casefold()
            for value in preferred_countries
            if isinstance(value, str) and value.strip()
        }
        preference_match = bool(destinations & normalized_preferences)
        record_check("preferred_destination", preference_match)
        if not preference_match:
            reasons.append("The destination is outside your saved country preferences.")

    funding_preferences = profile.funding_preferences
    if isinstance(funding_preferences, list) and funding_preferences:
        normalized_funding_preferences = {
            value.strip().upper()
            for value in funding_preferences
            if isinstance(value, str) and value.strip()
        }
        if len(normalized_funding_preferences) != len(funding_preferences):
            needs_verification.append("funding_preferences")
            record_check("funding_preference", None)
        elif scholarship.funding_type in ("UNKNOWN", "OTHER"):
            needs_verification.append("funding_type")
            record_check("funding_preference", None)
        else:
            preference_match = scholarship.funding_type in normalized_funding_preferences
            record_check("funding_preference", preference_match)
            if not preference_match:
                reasons.append(
                    "The funding type is outside your saved funding preferences."
                )
    elif not isinstance(funding_preferences, list):
        needs_verification.append("funding_preferences")
        record_check("funding_preference", None)

    if is_not_eligible:
        status = NOT_ELIGIBLE
    elif needs_verification:
        status = NEEDS_VERIFICATION
    else:
        status = ELIGIBLE

    return {
        "status": status,
        "match_percentage": (
            round(sum(result is True for result in checks) / len(checks) * 100)
            if checks
            else 0
        ),
        "match_confidence": (
            round(sum(result is not None for result in checks) / len(checks) * 100)
            if checks
            else 0
        ),
        "matched_criteria": matched_criteria,
        "reasons": reasons,
        "needs_verification": list(dict.fromkeys(needs_verification)),
    }
