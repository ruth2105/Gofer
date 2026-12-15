# GOFER EXAM Opportunities System Guide

## Overview

GOFER EXAM has a global opportunity data model supporting:

✅ **Scholarships** (via dedicated Scholarship model)
✅ **Jobs**
✅ **Internships**
✅ **Fellowships**
✅ **Exchange Programs**
✅ **Training Programs**
✅ **Research Opportunities**
✅ **Competitions**
✅ **Grants**

Automatic collection is only available for sources with a supported adapter,
database configuration, and explicit activation. A supported category does not
by itself mean a live source currently supplies it.

The system is built on two complementary models:
1. **`Scholarship`** - Dedicated model for academic scholarships
2. **`Opportunity`** - Unified model for all other opportunity types

---

## Architecture

### Models

#### 1. Scholarship Model (`apps/scholarships/models.py`)

**Purpose**: Academic scholarships with detailed financial and eligibility tracking

**Key Features**:
- Scholarship types: Full, Partial, Merit, Need-based, Research, Athletic
- Education levels: Undergraduate through Postdoctoral, Research, Exchange, Fellowships
- Program types: General, Research, Exchange, Short courses, Summer/Winter schools
- Provider types: Government, University, International org, Foundation, Private, Research, Embassy
- Funding details: Tuition coverage %, stipend amount, accommodation, travel, health insurance
- **Global eligibility**: Nationality-based (`target_countries`, `excluded_countries`)
- **Residence eligibility**: Country of residence requirements
- Application tracking: GPA, age limits, work experience, English tests
- Status: Open, Upcoming, Closed, Expired
- Verification: Linked to `OpportunitySourceRecord` for source verification

**Eligibility Options**:
```python
nationality_eligibility = 'ALL' | 'SPECIFIC' | 'NOT_CONFIRMED'
target_countries = ['ET', 'KE', 'UG', ...]  # ISO alpha-2 codes
excluded_countries = ['XY', ...]

residence_eligibility = 'ALL' | 'SPECIFIC' | 'NOT_CONFIRMED'
eligible_residence_countries = ['ET', ...]
excluded_residence_countries = [...]
```

#### 2. Opportunity Model (`apps/opportunities/models.py`)

**Purpose**: Jobs, internships, fellowships, and other non-scholarship opportunities

**Supported Categories**:
```python
CATEGORY_CHOICES = [
    ('JOB', 'Job'),
    ('INTERNSHIP', 'Internship'),
    ('FELLOWSHIP', 'Fellowship'),
    ('EXCHANGE', 'Exchange Program'),
    ('TRAINING', 'Training'),
    ('RESEARCH', 'Research'),
    ('COMPETITION', 'Competition'),
    ('GRANT', 'Grant'),
    ('OTHER', 'Other'),
]
```

**Key Features**:
- Education levels: High School → Doctorate, All Levels
- Employment details: Type (full/part/contract), Mode (on-site/hybrid/remote)
- Compensation: Paid/Unpaid, amount, currency, period (hourly/monthly/annual)
- Experience requirements: Years, skills, duration
- **Global eligibility**: Same nationality-based system as scholarships
- Status: Upcoming, Open, Closed, Expired
- Verification: Linked to `OpportunitySourceRecord`

**Eligibility Options**:
```python
eligibility_scope = 'UNSPECIFIED' | 'ETHIOPIA_ONLY' | 'ETHIOPIA_AND_OTHERS' | 'OTHER_NATIONALITIES'
eligible_nationalities = ['ET', 'KE', ...]  # ISO alpha-2
excluded_nationalities = [...]
```

#### 3. OpportunitySource Model

**Purpose**: Registry of approved official sources for opportunity collection

**Source Types**:
- Official Provider
- University
- Government
- Organization
- RSS Feed
- API

**Collection Methods**:
- API
- RSS
- Structured Data
- Permitted HTML (with robots.txt compliance)

**Features**:
- Health monitoring: Healthy, Degraded, Failing, Disabled
- Collection scheduling (hourly intervals)
- Error tracking
- Reliability status
- Active/inactive toggle

#### 4. OpportunitySourceRecord Model

**Purpose**: Source-specific observations before they become published opportunities

**Workflow**:
1. **Collected** → Status: `DISCOVERED`
2. **Admin Review** → Status: `NEEDS_REVIEW`
3. **Admin Verification** → Status: `VERIFIED` (requires admin approval)
4. **Publication** → Links to public `Opportunity` or `Scholarship`

**Record Types**:
- `SCHOLARSHIP` - Becomes a published Scholarship
- `PROGRAM_REFERENCE` - Reference only, not published
- `OPPORTUNITY` - Becomes a published Opportunity

**Verification Requirements**:
- Verified by ADMIN or SUPERADMIN
- Source must be active
- Deadline must be valid
- Official URLs must match
- Eligibility must match

---

## Current Implementation Status

### ✅ Fully Implemented

**Models**:
- ✅ Scholarship model with comprehensive fields
- ✅ Opportunity model supporting 9 categories
- ✅ OpportunitySource for official source registry
- ✅ OpportunitySourceRecord for verification workflow
- ✅ CollectionRun for tracking collection attempts

**API Endpoints**:
- ✅ `/api/v1/scholarships/` - List and retrieve scholarships
- ✅ `/api/v1/opportunities/` - List and retrieve opportunities
- ✅ `/api/v1/opportunities/for-you/` - Student-only deterministic opportunity matching
- ✅ `/api/v1/applications/saved-opportunities/` - Student-owned save and application-status tracker
- ✅ Public filtering by category, country, level, status
- ✅ Nationality-based filtering
- ✅ Search across title, organization, description

The For You endpoint uses confirmed nationality and education-level fields.
Missing or unstructured eligibility requirements are returned as
`NEEDS_VERIFICATION`; the matcher does not interpret free text or use AI.
Students can save only currently public, verified opportunities and set a
private status of `SAVED`, `PLANNING`, or `APPLIED`. The additive
`applications.0002_savedopportunity_and_more` migration creates this tracker
without altering existing application records. Production migration and
deployment remain subject to explicit approval.

**Filtering**:
- ✅ Category (JOB, INTERNSHIP, FELLOWSHIP, etc.)
- ✅ Country (destination)
- ✅ Education level
- ✅ Status (OPEN, UPCOMING)
- ✅ Employment type, work mode
- ✅ Compensation status (PAID, UNPAID)
- ✅ Nationality eligibility
- ✅ Featured opportunities

**Security**:
- ✅ Only verified, available sources shown to public
- ✅ Expired opportunities automatically hidden
- ✅ Admin-only access for creation/editing
- ✅ Rate limiting on public API
- ✅ Source health monitoring

### Collection and rollout status

The existing Render schedules already run collection every six hours and expire
past-deadline listings daily. They collect only sources registered and activated
in the production database. No production source rows are added automatically.

The scholarship registry defines these official sources:

- Chevening Scholarships
- Erasmus Mundus Joint Masters (European Commission EACEA RSS)
- Türkiye Scholarships Full-Time Programs
- Japanese Government MEXT Scholarship
- Commonwealth Master’s Scholarships

The separate opportunity registry defines EURAXESS Research Job Listings and
the U.S. National Science Foundation Funding Opportunities RSS feed. EURAXESS
stages individual jobs from listing cards when some detail pages cannot be
retrieved; these partial runs are marked degraded and require review. The NSF
feed stages official grant-program pages, but entries may omit application
deadlines, which administrators must verify from each official detail page
before publishing. Both sources are inactive by default. A dedicated filtered
internship feed and separate verified fellowship/training feeds have not been
validated. Erasmus Mundus RSS entries are programme references, not confirmed,
currently open scholarship awards.

Registry commands list by default and create inactive source rows with `--apply`.
A manual collection test can run against one inactive source; this does not
activate it or publish its records. Activation requires a healthy collection run.

```bash
python manage.py register_official_scholarship_sources --apply
python manage.py collect_scholarship_sources --source-id <UUID> --include-inactive
python manage.py register_official_scholarship_sources --apply --activate

python manage.py register_official_opportunity_sources --apply
python manage.py collect_opportunity_sources --source-id <UUID> --include-inactive
python manage.py register_official_opportunity_sources --apply --activate
```

For ongoing collection, the existing six-hour cron handles active sources.
Review records in Django admin, use **Verify selected records** as an
administrator, then explicitly publish the linked item under **Opportunities**.
The legacy `publish_collected_opportunities --apply` command is disabled; it
cannot create a synthetic administrator or bypass review.

---

## Adding New Opportunities

### Via Django Admin

1. **Register a supported source** (one-time per feed)
   ```
   - Name: "UN Jobs"
   - Organization: "United Nations"
   - Base URL: https://careers.un.org/
   - Source Type: ORGANIZATION
   - Collection Method: PERMITTED_HTML or API
   - Keep inactive until a manual collection has succeeded
   ```

2. **Collect Opportunities** (automated or manual)
   - Automated: Configure collector in OpportunitySource
   - Manual: Create OpportunitySourceRecord directly

3. **Review OpportunitySourceRecord**
   - Confirm the source page, application URL, deadline, and extracted facts
   - Correct the linked Opportunity and source-record facts before verification
   - Use the admin action to mark the record verified

4. **Create Opportunity**
   ```python
   title = "UN Internship Programme"
   category = "INTERNSHIP"
   organization = "United Nations"
   country = "USA"
   location = "New York"
   level = "UNDERGRADUATE" or "GRADUATE"
   
   employment_type = "TEMPORARY"
   work_mode = "ON_SITE"
   compensation_status = "PAID" or "UNPAID"
   compensation_amount = 1000
   compensation_currency = "USD"
   compensation_period = "MONTHLY"
   
   eligibility_scope = "OTHER_NATIONALITIES"
   eligible_nationalities = ["ALL"]  # Or specific codes
   
   application_deadline = "2027-12-31"
   application_url = "https://careers.un.org/apply"
   
   is_published = True
   status = "OPEN"
   ```

5. **Publish**
   - Set `is_published = True`
   - Ensure OpportunitySourceRecord is verified
   - Opportunity appears in public API

### Via API (Admin Only)

```bash
POST /api/v1/opportunities/
Authorization: Bearer <admin-token>
Content-Type: application/json

{
  "title": "Software Engineering Internship",
  "category": "INTERNSHIP",
  "organization": "Google",
  "country": "USA",
  "location": "Mountain View, CA",
  "description": "Full description here...",
  "short_description": "Brief summary...",
  
  "level": "UNDERGRADUATE",
  "employment_type": "TEMPORARY",
  "work_mode": "HYBRID",
  "compensation_status": "PAID",
  "compensation_amount": 5000,
  "compensation_currency": "USD",
  "compensation_period": "MONTHLY",
  "duration": "3 months",
  
  "eligibility_scope": "OTHER_NATIONALITIES",
  "eligible_nationalities": [],
  "eligibility": ["Currently enrolled in CS program", "GPA 3.0+"],
  "required_skills": ["Python", "JavaScript", "Git"],
  "documents_required": ["Resume", "Cover Letter", "Transcript"],
  
  "application_deadline": "2027-06-30",
  "application_url": "https://careers.google.com/apply/123",
  "official_website": "https://careers.google.com/",
  
  "is_published": false,  # Publish after verification
  "status": "OPEN"
}
```

---

## Expanding to New Categories

The Opportunity model already supports these categories through the `category` field:

### Currently Supported

| Category | Description | Example |
|----------|-------------|---------|
| `JOB` | Full-time, part-time, contract employment | Software Engineer at UN |
| `INTERNSHIP` | Temporary work experience | Summer internship at World Bank |
| `FELLOWSHIP` | Professional development programs | Fulbright Fellowship |
| `EXCHANGE` | Student/professional exchange | Erasmus Mundus Exchange |
| `TRAINING` | Skills training, workshops, courses | Leadership Training Program |
| `RESEARCH` | Research positions, grants | Postdoctoral Research Position |
| `COMPETITION` | Contests, challenges | Innovation Challenge |
| `GRANT` | Funding opportunities | Small Business Grant |
| `OTHER` | Other opportunity types | Catch-all category |

### Adding New Categories

If you need additional categories (e.g., `VOLUNTEERING`, `CONFERENCE`, `SUMMER_SCHOOL`):

1. **Update Model**:
   ```python
   # In apps/opportunities/models.py
   CATEGORY_CHOICES = [
       # ... existing categories ...
       ('VOLUNTEERING', 'Volunteering'),
       ('CONFERENCE', 'Conference'),
       ('SUMMER_SCHOOL', 'Summer School'),
       ('LEADERSHIP', 'Leadership Program'),
       ('YOUTH_PROGRAM', 'Youth Program'),
   ]
   ```

2. **Create Migration**:
   ```bash
   python manage.py makemigrations opportunities
   python manage.py migrate
   ```

3. **Update API Documentation**:
   - Categories automatically appear in API schema
   - Update any frontend dropdowns/filters

---

## Opportunity Matching & Discovery

### For Students

**Browse by Category**:
```
GET /api/v1/opportunities/?category=INTERNSHIP
GET /api/v1/opportunities/?category=FELLOWSHIP
GET /api/v1/scholarships/
```

**Filter by Nationality**:
```
GET /api/v1/opportunities/?nationality=ET  # Ethiopia
GET /api/v1/scholarships/?nationality=KE   # Kenya
```

**Filter by Education Level**:
```
GET /api/v1/opportunities/?level=UNDERGRADUATE
GET /api/v1/scholarships/?level=GRADUATE
```

**Search**:
```
GET /api/v1/opportunities/?search=engineering
GET /api/v1/opportunities/?search=remote
```

**Combined Filters**:
```
GET /api/v1/opportunities/?category=JOB&country=USA&compensation_status=PAID&nationality=ET
```

---

## Source Collection System

### Collection Workflow

```
1. Register a supported OpportunitySource (inactive by default)
   ↓
2. Run a one-source manual collection check
   ↓
3. Creates linked OpportunitySourceRecords (status: NEEDS_REVIEW)
   ↓
4. Activate the healthy source for scheduled collection
   ↓
5. Admin Reviews and verifies (status: VERIFIED)
   ↓
6. Admin explicitly publishes the Opportunity/Scholarship
   ↓
7. Appears in Public API and public frontend
```

### Duplicate Detection

The system includes identity fingerprinting:
- `identity_fingerprint`: Hash of normalized title + organization
- `similarity_fingerprint`: Content similarity hash
- `content_hash`: Full content hash

Prevents:
- Same opportunity from multiple sources appearing twice
- Manual duplicate entries
- Stale/expired opportunities being republished

### Source Health Monitoring

Each `OpportunitySource` tracks:
- `last_success_at`: Last successful collection
- `last_failure_at`: Last failed collection
- `reliability_status`: HEALTHY, DEGRADED, FAILING, DISABLED
- `last_error_code`, `last_error_message`: Debugging info

**Automatic Actions**:
- If source becomes DISABLED → all linked opportunities unpublished
- If source becomes inactive → opportunities unpublished
- If source record verification expires → opportunity unpublished

---

## Security & Verification

### Publication Requirements

An opportunity can only be published (`is_published=True`) if:

1. ✅ **Status is valid**: `OPEN` or `UPCOMING`
2. ✅ **Deadline is valid**: Not expired (or no deadline)
3. ✅ **URL exists**: Application URL or official website
4. ✅ **Source is verified**: At least one verified OpportunitySourceRecord
5. ✅ **Source is active**: OpportunitySource `is_active=True`
6. ✅ **Admin verified**: Verified by ADMIN or SUPERADMIN user
7. ✅ **Eligibility matches**: Source record eligibility matches opportunity
8. ✅ **All sources valid**: No unverified source records linked

### Verification Workflow

```python
# OpportunitySourceRecord verification requirements
verification_status = 'VERIFIED'
source_status = 'AVAILABLE'
verified_at = timezone.now()
verified_by = current_admin_user  # Must be ADMIN or SUPERADMIN
source.is_active = True
normalized_deadline >= today  # Or None
```

### Prevents

- ❌ Fake opportunities (requires verified source)
- ❌ Expired opportunities (deadline check)
- ❌ Inactive sources (source health check)
- ❌ Unverified claims (admin approval required)
- ❌ Eligibility mismatches (strict field comparison)

---

## API Examples

### List All Opportunities

```bash
GET /api/v1/opportunities/
```

**Response**:
```json
{
  "count": 150,
  "next": "...",
  "previous": null,
  "results": [
    {
      "id": "uuid",
      "title": "UN Internship Programme",
      "slug": "un-internship-programme",
      "category": "INTERNSHIP",
      "organization": "United Nations",
      "country": "USA",
      "location": "New York",
      "compensation_status": "PAID",
      "application_deadline": "2027-12-31",
      "verified_sources": [
        {
          "url": "https://careers.un.org/...",
          "organization": "United Nations",
          "verified_at": "2026-11-01T12:00:00Z",
          "verified_by": "Gofer Exam administrator"
        }
      ]
    }
  ]
}
```

### Filter Internships for Ethiopian Students

```bash
GET /api/v1/opportunities/?category=INTERNSHIP&nationality=ET
```

### Search for Remote Engineering Jobs

```bash
GET /api/v1/opportunities/?category=JOB&work_mode=REMOTE&search=engineering
```

### Get Opportunity Details

```bash
GET /api/v1/opportunities/un-internship-programme/
```

---

## Frontend Integration

### Category Navigation

```typescript
const categories = [
  { value: 'JOB', label: 'Jobs' },
  { value: 'INTERNSHIP', label: 'Internships' },
  { value: 'FELLOWSHIP', label: 'Fellowships' },
  { value: 'EXCHANGE', label: 'Exchange Programs' },
  { value: 'TRAINING', label: 'Training' },
  { value: 'RESEARCH', label: 'Research' },
  { value: 'COMPETITION', label: 'Competitions' },
  { value: 'GRANT', label: 'Grants' },
];
```

### Fetching Opportunities

```typescript
// Fetch all opportunities
const opportunities = await fetch('/api/v1/opportunities/');

// Filter by category
const internships = await fetch('/api/v1/opportunities/?category=INTERNSHIP');

// Filter by nationality
const ethiopianOpps = await fetch('/api/v1/opportunities/?nationality=ET');

// Combined filters
const url = new URL('/api/v1/opportunities/', API_BASE);
url.searchParams.set('category', 'JOB');
url.searchParams.set('country', 'USA');
url.searchParams.set('compensation_status', 'PAID');
const jobs = await fetch(url);
```

---

## Admin Dashboard Requirements

### Opportunity Management

**List View**:
- Filter by: Category, Status, Is Published, Is Featured
- Search by: Title, Organization, Country
- Actions: Publish, Unpublish, Feature, Delete
- Bulk actions: Publish selected, Unpublish selected

**Detail/Edit View**:
- All fields editable
- Source record verification status visible
- Preview before publishing
- Validation errors shown clearly

### Source Management

**OpportunitySource List**:
- Filter by: Source Type, Reliability Status, Is Active
- Health indicators (last success, last failure)
- Collection controls: Run Now, Enable, Disable

**Source Record Review**:
- Filter by: Verification Status, Source, Date Range
- Bulk verification workflow
- Duplicate detection alerts
- Link to opportunity/scholarship
- Preview source content

---

## Migration from Old System

If migrating from an old system:

1. **Export existing data** to CSV/JSON
2. **Map fields** to new model structure
3. **Create OpportunitySource** records for each source
4. **Import as OpportunitySourceRecords** (status: NEEDS_REVIEW)
5. **Admin reviews and verifies** each record
6. **Create Opportunities** from verified records
7. **Publish** after verification

---

## Best Practices

### For Data Quality

✅ **Always verify sources**: Never publish without OpportunitySourceRecord
✅ **Keep deadlines updated**: Regularly check and update expired deadlines
✅ **Monitor source health**: Review failing sources weekly
✅ **Use structured eligibility**: Prefer ISO codes over free text
✅ **Link official URLs**: Always include application or official website

### For Performance

✅ **Use prefetch_related**: For source_records in querysets
✅ **Index common filters**: Category, country, deadline already indexed
✅ **Cache public listings**: Consider caching popular filter combinations
✅ **Paginate results**: API defaults to 20 items per page

### For Security

✅ **Admin-only creation**: Never allow public submission
✅ **Require verification**: Enforce source verification before publication
✅ **Rate limit API**: Already configured (100 requests/hour public)
✅ **Validate URLs**: Normalize and validate all URLs
✅ **Sanitize input**: Django handles SQL injection, but validate JSON fields

---

## Summary

✅ **Comprehensive**: Supports scholarships + 9 opportunity categories
✅ **Global**: Nationality-based eligibility for international opportunities
✅ **Verified**: Source verification workflow prevents fake listings
✅ **Flexible**: Easy to add new categories or fields
✅ **Secure**: Admin-only creation, verification requirements
✅ **Discoverable**: Powerful filtering, search, and sorting
✅ **Production-Ready**: Models, serializers, views, and API all implemented

**Next Steps**:
1. Populate OpportunitySource registry with official sources
2. Configure automated collectors for key sources
3. Build admin UI for reviewing OpportunitySourceRecords
4. Create frontend category pages for each opportunity type
5. Implement student profile matching (next task)
