ELIGIBLE = 'ELIGIBLE'
NOT_ELIGIBLE = 'NOT_ELIGIBLE'
NEEDS_VERIFICATION = 'NEEDS_VERIFICATION'

LEVEL_ALIASES = {
    'HIGH SCHOOL': 'HIGH_SCHOOL',
    'HIGH_SCHOOL': 'HIGH_SCHOOL',
    'UNDERGRADUATE': 'UNDERGRADUATE',
    'BACHELOR': 'UNDERGRADUATE',
    'BACHELORS': 'UNDERGRADUATE',
    'BACHELOR DEGREE': 'UNDERGRADUATE',
    'GRADUATE': 'GRADUATE',
    'MASTER': 'GRADUATE',
    'MASTERS': 'GRADUATE',
    'MASTER DEGREE': 'GRADUATE',
    'POSTGRADUATE': 'POSTGRADUATE',
    'DOCTORATE': 'DOCTORATE',
    'DOCTORAL': 'DOCTORATE',
    'PHD': 'DOCTORATE',
}


def _normalize_level(value):
    normalized = ' '.join((value or '').replace('-', ' ').replace('_', ' ').upper().split())
    return LEVEL_ALIASES.get(normalized)


def match_opportunity(profile, opportunity):
    checks = []
    reasons = []
    needs_verification = []
    is_not_eligible = False

    nationality = profile.nationality_country_id
    eligible_nationalities = opportunity.eligible_nationalities or []
    excluded_nationalities = opportunity.excluded_nationalities or []
    if not nationality or opportunity.eligibility_scope == 'UNSPECIFIED':
        checks.append(None)
        needs_verification.append('nationality_eligibility')
    elif nationality in excluded_nationalities:
        checks.append(False)
        is_not_eligible = True
        reasons.append('Your nationality is explicitly excluded.')
    elif opportunity.eligibility_scope == 'ETHIOPIA_ONLY':
        is_eligible = nationality == 'ET'
        checks.append(is_eligible)
        if not is_eligible:
            is_not_eligible = True
            reasons.append('This opportunity is limited to Ethiopian applicants.')
    elif nationality in eligible_nationalities:
        checks.append(True)
    elif eligible_nationalities:
        checks.append(False)
        is_not_eligible = True
        reasons.append('Your nationality is not in the listed eligible nationalities.')
    else:
        checks.append(None)
        needs_verification.append('nationality_eligibility')

    target_level = _normalize_level(profile.target_degree_level)
    if not target_level:
        target_level = _normalize_level(profile.current_education_level)
    if opportunity.level == 'ALL_LEVELS':
        checks.append(True)
    elif not target_level:
        checks.append(None)
        needs_verification.append('education_level')
    elif target_level == opportunity.level:
        checks.append(True)
    else:
        checks.append(False)
        is_not_eligible = True
        reasons.append('The opportunity education level does not match your profile.')

    required_skills = opportunity.required_skills or []
    if required_skills:
        profile_skills = {
            skill.name.strip().casefold()
            for skill in profile.skills.all()
            if skill.name.strip()
        }
        normalized_required_skills = {
            skill.strip().casefold()
            for skill in required_skills
            if isinstance(skill, str) and skill.strip()
        }
        if (
            len(normalized_required_skills) != len(required_skills)
            or not normalized_required_skills.issubset(profile_skills)
        ):
            checks.append(None)
            needs_verification.append('required_skills')
        else:
            checks.append(True)

    eligibility_details = opportunity.eligibility or []
    if (
        eligibility_details
        or opportunity.eligibility_notes
        or opportunity.experience_requirement
        or opportunity.minimum_experience_years is not None
    ):
        checks.append(None)
        needs_verification.append('eligibility_details')

    status = (
        NOT_ELIGIBLE
        if is_not_eligible
        else NEEDS_VERIFICATION
        if needs_verification
        else ELIGIBLE
    )
    return {
        'status': status,
        'match_percentage': (
            round(sum(check is True for check in checks) / len(checks) * 100)
            if checks else 0
        ),
        'match_confidence': (
            round(sum(check is not None for check in checks) / len(checks) * 100)
            if checks else 0
        ),
        'reasons': reasons,
        'needs_verification': list(dict.fromkeys(needs_verification)),
    }
