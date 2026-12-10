# GOFER EXAM Student Profile & Intelligent Matching Guide

## Overview

GOFER EXAM provides a **comprehensive student profile system** with **intelligent scholarship matching** that evaluates eligibility based on structured criteria.

### ✅ Current Implementation Status

**Fully Implemented**:
- ✅ Comprehensive student profile with 40+ fields
- ✅ Education history (multiple degrees)
- ✅ Work experience tracking
- ✅ Skills management with proficiency levels
- ✅ Profile completion tracking and percentage
- ✅ Intelligent scholarship matching algorithm
- ✅ Match percentage and confidence scores
- ✅ Transparent eligibility reasoning
- ✅ Missing information detection
- ✅ Preference-based filtering
- ✅ Country validation (nationality & residence)
- ✅ RESTful API for all operations

---

## Student Profile Architecture

### Core Profile Fields

#### Personal Information
- Date of birth (calculates age automatically)
- Gender
- Nationality (with ISO alpha-2 code validation)
- Passport number
- Address, city, postal code
- Country of residence (with ISO alpha-2 code validation)
- Emergency contact details

#### Educational Background
- Current education level (High School, Undergraduate, Graduate, Postgraduate)
- School/University name
- Field of study
- Graduation year
- GPA (0-4.0 scale)

#### Study Abroad Preferences
- Target countries (validated ISO codes)
- Target degree level
- Preferred fields of study
- Budget range
- Funding preferences (Fully funded, Partially funded, etc.)

#### Test Scores
- English test type (IELTS, TOEFL, PTE, etc.)
- English test score
- GRE, GMAT, SAT scores

#### Profile Status
- Profile completion percentage (auto-calculated)
- Profile completed flag (≥80% completion)
- Active applicant status
- Reward points

### Education History Model

Students can add multiple education records:

```python
{
  "institution_name": "University of Addis Ababa",
  "degree_level": "BACHELOR",  # HIGH_SCHOOL, ASSOCIATE, BACHELOR, MASTER, DOCTORATE, DIPLOMA, CERTIFICATE
  "field_of_study": "Computer Science",
  "country": "ET",  # ISO alpha-2 code
  "start_date": "2018-09-01",
  "end_date": "2022-06-30",
  "is_current": false,
  "gpa": 3.75,
  "gpa_scale": 4.0,
  "achievements": "Dean's List, Summa Cum Laude",
  "description": "Focused on AI and Machine Learning"
}
```

**Features**:
- Multiple education records supported
- Tracks current education (no end date)
- GPA with configurable scale (4.0, 5.0, 10.0)
- Country validation via registered countries
- Achievements and honors tracking

### Work Experience Model

Students can add multiple work experience records:

```python
{
  "company_name": "Tech Solutions Inc.",
  "position_title": "Software Engineer",
  "employment_type": "FULL_TIME",  # FULL_TIME, PART_TIME, INTERNSHIP, CONTRACT, FREELANCE, VOLUNTEER
  "location": "Addis Ababa",
  "country": "ET",
  "start_date": "2022-07-01",
  "end_date": "2024-10-31",
  "is_current": false,
  "description": "Developed web applications using Python and React",
  "skills_used": ["Python", "React", "Django", "PostgreSQL"]
}
```

**Features**:
- Multiple work experience records
- Tracks current position (no end date)
- Employment type classification
- Skills used per position
- Automatic work experience calculation for eligibility

### Skills Model

Students can add skills with proficiency levels:

```python
{
  "name": "Python Programming",
  "category": "TECHNICAL",  # TECHNICAL, LANGUAGE, SOFT_SKILL, ACADEMIC, OTHER
  "proficiency": "ADVANCED",  # BEGINNER, INTERMEDIATE, ADVANCED, EXPERT
  "years_of_experience": 5
}
```

**Features**:
- Categorized skills
- Proficiency tracking
- Years of experience
- Duplicate prevention (case-insensitive)

---

## Profile Completion System

### Completion Tracking

The system automatically calculates profile completion based on **8 required fields**:

Required Fields:
1. Date of birth
2. Nationality
3. Current education level
4. School name
5. Field of study
6. Target countries
7. Target degree level
8. Preferred fields

### Completion Calculation

```python
profile.get_profile_completion_details()
# Returns:
{
  "percentage": 75.0,
  "missing_fields": ["date_of_birth", "target_countries"],
  "is_completed": False  # True if ≥80%
}
```

**Profile is considered complete at ≥80% completion**

### Auto-Update

Profile completion recalculates automatically when:
- Student updates profile via API
- Any required field is added or removed
- Student saves changes

---

## Intelligent Matching Algorithm

### How Matching Works

The matching algorithm evaluates scholarships against student profiles using **structured criteria only**. It does NOT:
- ❌ Guess or infer missing information
- ❌ Interpret free-text eligibility
- ❌ Make assumptions about nationality
- ❌ Auto-convert between degree levels

It DOES:
- ✅ Compare structured fields (nationality, GPA, degree level)
- ✅ Calculate match percentage based on criteria met
- ✅ Report missing information transparently
- ✅ Provide clear eligibility reasons
- ✅ Track match confidence score

### Match Statuses

| Status | Meaning | Example |
|--------|---------|---------|
| `ELIGIBLE` | All criteria matched, profile complete | Student meets all requirements |
| `NOT_ELIGIBLE` | Fails one or more criteria | GPA below requirement |
| `NEEDS_VERIFICATION` | Missing information or unconfirmed | Nationality not in profile |

### Match Scoring

**Match Percentage**: % of criteria the student meets
```
matched_criteria / total_criteria * 100
```

**Match Confidence**: % of criteria that can be evaluated
```
evaluable_criteria / total_criteria * 100
```

**Example**:
- 10 total criteria
- 7 criteria matched ✓
- 2 criteria failed ✗
- 1 criteria unknown ?

Result:
- Match Percentage: 70% (7/10)
- Match Confidence: 90% (9/10)
- Status: NOT_ELIGIBLE

---

## Matching Criteria

### 1. Nationality Eligibility ⭐ **Critical**

**Checks**:
- Student nationality matches scholarship `target_countries`
- Student nationality NOT in `excluded_countries`
- Respects `nationality_eligibility` setting (ALL, SPECIFIC, NOT_CONFIRMED)

**Outcomes**:
- ✓ ELIGIBLE: Nationality in target list, not excluded
- ✗ NOT_ELIGIBLE: Nationality excluded or not in list
- ? NEEDS_VERIFICATION: Nationality not in profile or eligibility unconfirmed

**Example**:
```python
# Scholarship
target_countries = ["ET", "KE", "UG"]
excluded_countries = []
nationality_eligibility = "SPECIFIC"

# Student
nationality_country.code = "ET"

# Result: ✓ ELIGIBLE (matches target countries)
```

### 2. Residence Eligibility

**Checks**:
- Student residence country matches `eligible_residence_countries`
- Student residence NOT in `excluded_residence_countries`
- Respects `residence_eligibility` setting

**Similar to nationality eligibility**

### 3. Degree Level

**Checks**:
- Student `target_degree_level` matches scholarship `level`
- Only applies to: UNDERGRADUATE, GRADUATE, POSTGRADUATE, DOCTORATE, POSTDOCTORAL

**Degree Aliases** (normalized automatically):
- "BACHELOR", "BACHELORS", "BACHELOR'S" → UNDERGRADUATE
- "MASTER", "MASTERS", "MASTER'S" → POSTGRADUATE
- "PHD", "PH.D." → DOCTORATE
- "POSTDOC" → POSTDOCTORAL

**Example**:
```python
# Scholarship
level = "POSTGRADUATE"

# Student
target_degree_level = "MASTER"  # Normalized to POSTGRADUATE

# Result: ✓ ELIGIBLE
```

### 4. GPA Requirement

**Checks**:
- Student GPA ≥ scholarship `required_gpa`

**Example**:
```python
# Scholarship
required_gpa = 3.0

# Student
gpa = 3.75

# Result: ✓ ELIGIBLE
```

### 5. Field of Study

**Checks**:
- Student `field_of_study` in scholarship `fields` list
- Case-insensitive comparison

**Example**:
```python
# Scholarship
fields = ["Computer Science", "Software Engineering", "Data Science"]

# Student
field_of_study = "computer science"  # Normalized to lowercase

# Result: ✓ ELIGIBLE
```

### 6. Age Requirements

**Checks**:
- Student age (calculated from date_of_birth) within range
- `minimum_age` ≤ student age ≤ `maximum_age`

**Example**:
```python
# Scholarship
minimum_age = 18
maximum_age = 35

# Student
date_of_birth = "1995-05-15"  # Age: 29

# Result: ✓ ELIGIBLE
```

### 7. Work Experience

**Checks**:
- Total work experience years ≥ `minimum_work_experience_years`
- Calculates from all WorkExperience records
- Merges overlapping employment periods

**Example**:
```python
# Scholarship
minimum_work_experience_years = 2

# Student work experience:
# - Job 1: 2020-01-01 to 2022-06-30 (2.5 years)
# - Job 2: 2022-07-01 to 2024-11-01 (2.3 years)
# Total: 4.8 years

# Result: ✓ ELIGIBLE
```

### 8. Required Skills

**Checks**:
- All scholarship `required_skills` present in student skills
- Case-insensitive comparison

**Example**:
```python
# Scholarship
required_skills = ["Python", "JavaScript", "SQL"]

# Student skills
skills = ["Python", "JavaScript", "SQL", "React", "Django"]

# Result: ✓ ELIGIBLE (has all required + extras)
```

### 9. English Test Requirements

**Checks**:
- Student test type in scholarship `required_english_tests`
- Student score ≥ minimum in `english_score_requirements`

**Test Code Normalization**:
- "IELTS", "TOEFL iBT", "PTE Academic" → normalized, spaces/hyphens removed

**Example**:
```python
# Scholarship
required_english_tests = ["IELTS", "TOEFL"]
english_score_requirements = {
  "IELTS": 6.5,
  "TOEFL": 90
}

# Student
english_test_type = "IELTS"
english_test_score = 7.0

# Result: ✓ ELIGIBLE
```

### 10. Destination Preference ⚠️ **Soft Match**

**Checks**:
- Scholarship destination in student `target_countries` preferences

**Note**: This is a **preference**, not a requirement. Failing this check does NOT make student ineligible, but lowers match percentage.

**Example**:
```python
# Scholarship
country = "United Kingdom"

# Student
target_countries = ["UK", "United States", "Canada"]

# Result: ✓ Matched (UK matches United Kingdom)
```

### 11. Funding Preference ⚠️ **Soft Match**

**Checks**:
- Scholarship `funding_type` in student `funding_preferences`

**Note**: Preference only, not a requirement.

**Example**:
```python
# Scholarship
funding_type = "FULLY_FUNDED"

# Student
funding_preferences = ["FULLY_FUNDED", "PARTIALLY_FUNDED"]

# Result: ✓ Matched
```

---

## API Endpoints

### Profile Management

#### Get Current Student Profile
```bash
GET /api/v1/students/profile/

Authorization: Bearer <token>
```

**Response**:
```json
{
  "id": "uuid",
  "date_of_birth": "1995-05-15",
  "nationality": "Ethiopia",
  "nationality_country": "ET",
  "residence_country": "ET",
  "current_education_level": "UNDERGRADUATE",
  "school_name": "University of Addis Ababa",
  "field_of_study": "Computer Science",
  "target_countries": ["GB", "US", "CA"],
  "target_degree_level": "POSTGRADUATE",
  "preferred_fields": ["Computer Science", "Data Science"],
  "funding_preferences": ["FULLY_FUNDED"],
  "english_test_type": "IELTS",
  "english_test_score": "7.5",
  "profile_completed": true,
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-11-01T12:00:00Z"
}
```

#### Update Profile
```bash
PATCH /api/v1/students/profile/

Authorization: Bearer <token>
Content-Type: application/json

{
  "date_of_birth": "1995-05-15",
  "nationality_country": "ET",
  "target_countries": ["GB", "US"],
  "target_degree_level": "POSTGRADUATE"
}
```

#### Get Profile Completion
```bash
GET /api/v1/students/profile/completion/

Authorization: Bearer <token>
```

**Response**:
```json
{
  "percentage": 87.5,
  "is_completed": true,
  "missing_fields": ["date_of_birth"]
}
```

### Education History

#### List Education
```bash
GET /api/v1/students/education/

Authorization: Bearer <token>
```

#### Add Education
```bash
POST /api/v1/students/education/

Authorization: Bearer <token>
Content-Type: application/json

{
  "institution_name": "University of Addis Ababa",
  "degree_level": "BACHELOR",
  "field_of_study": "Computer Science",
  "country": "ET",
  "start_date": "2018-09-01",
  "end_date": "2022-06-30",
  "is_current": false,
  "gpa": 3.75,
  "gpa_scale": 4.0
}
```

#### Update Education
```bash
PATCH /api/v1/students/education/{id}/

Authorization: Bearer <token>
Content-Type: application/json

{
  "gpa": 3.85,
  "achievements": "Dean's List"
}
```

#### Delete Education
```bash
DELETE /api/v1/students/education/{id}/

Authorization: Bearer <token>
```

### Work Experience

#### List Experience
```bash
GET /api/v1/students/work-experience/

Authorization: Bearer <token>
```

#### Add Experience
```bash
POST /api/v1/students/work-experience/

Authorization: Bearer <token>
Content-Type: application/json

{
  "company_name": "Tech Solutions Inc.",
  "position_title": "Software Engineer",
  "employment_type": "FULL_TIME",
  "country": "ET",
  "start_date": "2022-07-01",
  "is_current": true,
  "description": "Full-stack development",
  "skills_used": ["Python", "React", "PostgreSQL"]
}
```

### Skills

#### List Skills
```bash
GET /api/v1/students/skills/

Authorization: Bearer <token>
```

#### Add Skill
```bash
POST /api/v1/students/skills/

Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "Python Programming",
  "category": "TECHNICAL",
  "proficiency": "ADVANCED",
  "years_of_experience": 5
}
```

### Detailed Profile

#### Get Complete Profile
```bash
GET /api/v1/students/profile/detail/

Authorization: Bearer <token>
```

Returns profile + education + experience + skills in one response.

---

## Matching API Usage

### Get Matched Scholarships

```bash
GET /api/v1/scholarships/?nationality=ET

Authorization: Bearer <token>
```

**Response includes match data**:
```json
{
  "results": [
    {
      "id": "uuid",
      "name": "Commonwealth Master's Scholarship",
      "match_data": {
        "status": "ELIGIBLE",
        "match_percentage": 85,
        "match_confidence": 90,
        "matched_criteria": [
          "nationality",
          "degree_level",
          "gpa",
          "english_test",
          "preferred_destination"
        ],
        "reasons": [],
        "needs_verification": ["work_experience"]
      }
    }
  ]
}
```

---

## Best Practices

### For Students

✅ **Complete profile first**: 80%+ completion improves matching
✅ **Add all education**: Multiple degrees increase opportunities
✅ **Track work experience**: Counts toward eligibility
✅ **List all skills**: Helps with required skills matching
✅ **Keep test scores updated**: Critical for many scholarships
✅ **Set realistic preferences**: Improves relevance

### For Developers

✅ **Validate country codes**: Use ISO alpha-2 only
✅ **Normalize input**: Degree levels, test codes
✅ **Handle missing data**: Show "needs verification" gracefully
✅ **Explain ineligibility**: Display clear reasons
✅ **Show match percentage**: Help students understand fit
✅ **Respect privacy**: Profile data is sensitive

### For Admins

✅ **Encourage completion**: Remind students to complete profiles
✅ **Verify structured data**: Use country references, not free text
✅ **Keep scholarships updated**: Remove expired, update criteria
✅ **Monitor matching**: Review "needs verification" patterns

---

## Security & Privacy

### Data Protection

- ✅ **Authentication required**: All endpoints protected
- ✅ **Student-only access**: IsStudent permission enforced
- ✅ **Own data only**: Students can only see/edit their profiles
- ✅ **No public exposure**: Profile data never public
- ✅ **Secure storage**: Sensitive data encrypted at rest

### Field Validation

- ✅ **Country codes**: Validated against Country model
- ✅ **Date ranges**: End date must be after start date
- ✅ **GPA ranges**: 0.0 to 4.0 (or custom scale)
- ✅ **Duplicate prevention**: Skills, education uniqueness
- ✅ **Type checking**: JSON arrays, strings, dates

---

## Frontend Integration

### Profile Completion Widget

```typescript
const { percentage, is_completed, missing_fields } = await fetch(
  '/api/v1/students/profile/completion/'
).then(r => r.json());

// Show progress bar
<ProgressBar value={percentage} />

// Show missing fields
{!is_completed && (
  <Alert>
    Complete these fields: {missing_fields.join(', ')}
  </Alert>
)}
```

### Scholarship Matching Display

```typescript
const scholarship = {
  match_data: {
    status: 'ELIGIBLE',
    match_percentage: 85,
    matched_criteria: ['nationality', 'gpa', 'degree_level'],
    reasons: [],
    needs_verification: ['work_experience']
  }
};

// Show match badge
<Badge color={scholarship.match_data.status === 'ELIGIBLE' ? 'green' : 'yellow'}>
  {scholarship.match_data.match_percentage}% Match
</Badge>

// Show matched criteria
{scholarship.match_data.matched_criteria.map(criterion => (
  <Chip key={criterion} label={criterion} color="success" />
))}

// Show missing information
{scholarship.match_data.needs_verification.length > 0 && (
  <Alert severity="info">
    Add {scholarship.match_data.needs_verification.join(', ')} to improve matching
  </Alert>
)}
```

---

## Summary

✅ **Comprehensive Profile**: 40+ fields, education, experience, skills
✅ **Intelligent Matching**: Evaluates 11 eligibility criteria
✅ **Transparent**: Clear reasons, match %, confidence scores
✅ **Privacy-First**: Student-only access, secure storage
✅ **Production-Ready**: Full API, validation, error handling
✅ **Completion Tracking**: Auto-calculated, 80% threshold
✅ **Country Validation**: ISO codes, active countries only
✅ **Work Experience**: Automatic calculation, overlap handling
✅ **Skills Tracking**: Proficiency levels, categorization
✅ **Test Scores**: English tests with normalization

**Next Steps**:
1. Test profile creation and updates
2. Add education/experience/skills
3. Verify matching algorithm
4. Build frontend profile UI
5. Create profile completion widget
