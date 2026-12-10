# GOFER EXAM Source Collection System Guide

## Overview

GOFER EXAM includes a **production-ready, security-focused source collection system** for automatically gathering scholarship and opportunity data from official sources.

### ✅ Current Implementation Status

**Fully Implemented**:
- ✅ RSS/Atom feed collection
- ✅ JSON API collection
- ✅ Permitted HTML page scraping
- ✅ Robots.txt compliance checking
- ✅ Security controls (HTTPS-only, public IPs only, size limits)
- ✅ Duplicate detection (fingerprinting)
- ✅ Health monitoring and reliability tracking
- ✅ Error handling and retry logic
- ✅ Admin verification workflow
- ✅ Automatic unpublishing of failed sources

**Pre-configured Sources**:
1. **Chevening Scholarships** (UK Government)
2. **Erasmus Mundus** (European Commission RSS)
3. **Türkiye Scholarships** (Turkish Government)
4. **MEXT Scholarships** (Japanese Government)
5. **Commonwealth Master's Scholarships** (UK)

---

## Architecture

### Collection Flow

```
1. OpportunitySource registered (manual)
   ↓
2. Robots.txt checked for permission
   ↓
3. HTTPS connection established (security checks)
   ↓
4. Feed/Page fetched and parsed
   ↓
5. OpportunitySourceRecords created (status: DISCOVERED)
   ↓
6. Duplicate detection (fingerprinting)
   ↓
7. CollectionRun tracked (success/failure)
   ↓
8. Source health updated
   ↓
9. Admin reviews and verifies records
   ↓
10. Linked to Opportunity/Scholarship
   ↓
11. Published to public API
```

### Models

#### OpportunitySource
Registry of approved official sources with collection configuration

#### CollectionRun
Tracks each collection attempt with detailed statistics

#### OpportunitySourceRecord
Individual items collected from sources before publication

---

## Security Features

### Network Security

✅ **HTTPS-Only**: All sources must use HTTPS
✅ **Public IP Validation**: Prevents internal network access
✅ **DNS Resolution**: Custom hostname verification
✅ **SSL Certificate Validation**: Built-in
✅ **Timeout Protection**: 3-second connection timeout
✅ **Size Limits**: 1MB response limit, 200 items per feed

### Content Security

✅ **XML Entity Protection**: Blocks XXE attacks
✅ **Robots.txt Compliance**: Respects robots.txt rules
✅ **User-Agent Identification**: Clear identification in requests
✅ **No Authentication Bypass**: Never sends credentials
✅ **No CAPTCHA Bypass**: Only public feeds

### Data Integrity

✅ **Content Hashing**: SHA-256 fingerprints for change detection
✅ **Identity Fingerprinting**: Prevents duplicate publications
✅ **Similarity Detection**: Groups related opportunities
✅ **Bounded Payloads**: JSON size limits prevent memory issues

---

## Supported Collection Methods

### 1. RSS/Atom Feeds

**Best for**: Organizations with existing RSS feeds

**Configuration**:
```json
{
  "target": "scholarship",
  "feed_url": "https://example.org/scholarships/feed.xml",
  "source_url_field": "link",
  "id_field": "guid",
  "title_field": "title",
  "description_field": "description",
  "deadline_field": "application_deadline",
  "application_url_field": "application_url"
}
```

**Example Sources**:
- Erasmus Mundus (European Commission RSS)
- University scholarship feeds
- Government opportunity portals

### 2. JSON APIs

**Best for**: Organizations with JSON feeds

**Configuration**:
```json
{
  "target": "scholarship",
  "feed_url": "https://example.org/api/scholarships.json",
  "items_path": "data.scholarships",
  "title_field": "name",
  "source_url_field": "url",
  "id_field": "id",
  "deadline_field": "deadline",
  "provider_field": "organization",
  "destination_field": "country",
  "degree_level_field": "education_level",
  "facts": {
    "provider_type": "GOVERNMENT",
    "funding_type": "FULLY_FUNDED"
  }
}
```

**Supported Structures**:
- Flat arrays: `[{...}, {...}]`
- Nested: `{"data": {"items": [{...}]}}`
- Custom paths via `items_path`

### 3. Permitted HTML Scraping

**Best for**: Official pages without feeds

**Requirements**:
- Must respect robots.txt
- HTTPS only
- Official government/university domains

**Configuration**:
```json
{
  "target": "scholarship",
  "feed_url": "https://example.org/scholarships/masters",
  "html_title_contains": "Master",
  "html_section_fields": {
    "eligibility": ["Eligibility", "Who can apply"],
    "required_documents": ["Documents", "Requirements"],
    "benefits": ["Benefits", "What we offer"]
  },
  "application_link_contains": "Apply Now",
  "application_link_hosts": ["apply.example.org"],
  "html_closed_phrase": "applications are now closed",
  "html_open_phrase": "applications are open",
  "facts": {
    "provider": "Example University",
    "destination": "United Kingdom",
    "degree_level": "POSTGRADUATE",
    "provider_type": "UNIVERSITY"
  }
}
```

**What Gets Extracted**:
- Page title (from H1, meta tags, or title tag)
- Description (from meta description or og:description)
- Deadline (from meta tags or JSON-LD)
- Application URL (from links matching criteria)
- Structured sections (eligibility, documents, benefits)
- Status (open/closed based on page content)

---

## Field Mapping

### Standard Fields

| Config Field | Maps To | Type | Description |
|--------------|---------|------|-------------|
| `title_field` | `title` | String | Scholarship name |
| `source_url_field` | `official_url` | URL | Official page URL |
| `id_field` | `source_record_key` | String | Unique identifier |
| `description_field` | `description` | Text | Full description |
| `deadline_field` | `application_deadline` | Date | ISO date format |
| `application_url_field` | `application_url` | URL | Application link |

### Optional Fields

| Config Field | Maps To | Type |
|--------------|---------|------|
| `provider_field` | `provider` | String |
| `destination_field` | `country` | String |
| `degree_level_field` | `level` | Choice |
| `eligibility_field` | `eligibility` | List |
| `eligible_nationalities_field` | `target_countries` | ISO codes |
| `excluded_nationalities_field` | `excluded_countries` | ISO codes |
| `study_fields_field` | `fields` | List |
| `funding_type_field` | `funding_type` | Choice |
| `required_documents_field` | `documents_required` | List |
| `benefits_field` | `benefits` | List |
| `monthly_stipend_field` | `monthly_stipend_amount` | Decimal |
| `tuition_coverage_percent_field` | `tuition_coverage_percent` | Decimal (0-100) |
| `accommodation_provided_field` | `accommodation_provided` | Boolean |
| `travel_support_field` | `travel_support` | Boolean |
| `health_insurance_field` | `health_insurance` | Boolean |
| `required_gpa_field` | `required_gpa` | Decimal (0-4) |

### Source Facts

Use `facts` to set constant values for all items from a source:

```json
{
  "facts": {
    "provider": "Chevening",
    "destination": "United Kingdom",
    "degree_level": "POSTGRADUATE",
    "scholarship_type": "FULL",
    "funding_type": "FULLY_FUNDED",
    "provider_type": "GOVERNMENT",
    "tuition_coverage_percent": 100,
    "travel_support": true
  }
}
```

---

## Registering Sources

### Method 1: Pre-configured Sources (Recommended)

Five official sources are pre-configured and ready to use:

```bash
# List sources
python manage.py register_official_scholarship_sources

# Create source registrations (inactive)
python manage.py register_official_scholarship_sources --apply

# Test collection on inactive sources
python manage.py collect_scholarship_sources --source-id UUID

# Activate after successful test
python manage.py register_official_scholarship_sources --apply --activate
```

### Method 2: Django Admin

1. Go to Django Admin → Opportunities → Opportunity Sources
2. Click "Add Opportunity Source"
3. Fill in:
   - **Name**: "DAAD Scholarships"
   - **Organization**: "DAAD"
   - **Base URL**: "https://www.daad.de/en/scholarships/"
   - **Source Type**: GOVERNMENT
   - **Collection Method**: PERMITTED_HTML or RSS
   - **Collection Config**: JSON configuration
   - **Is Active**: False (test first)
   - **Collection Interval Hours**: 168 (weekly)

4. Test collection manually
5. Set Is Active = True

### Method 3: Python Script

```python
from apps.opportunities.models import OpportunitySource

source = OpportunitySource.objects.create(
    name="Fulbright Program",
    organization="Fulbright Commission",
    base_url="https://fulbright.state.gov/",
    source_type="GOVERNMENT",
    collection_method="PERMITTED_HTML",
    collection_config={
        "target": "scholarship",
        "feed_url": "https://fulbright.state.gov/opportunity/",
        "html_title_contains": "Fulbright",
        "facts": {
            "provider": "Fulbright Commission",
            "provider_type": "GOVERNMENT",
        }
    },
    collection_interval_hours=168,  # Weekly
    is_active=False,  # Test first
)
```

---

## Running Collections

### Manual Collection (Testing)

```bash
# Collect a specific source (by UUID)
python manage.py collect_scholarship_sources --source-id UUID

# Collect all active sources
python manage.py collect_scholarship_sources

# Collect only sources due for collection
python manage.py collect_scholarship_sources --due-only
```

### Scheduled Collection (Production)

**Option 1: Cron Job**

```bash
# Run every 6 hours
0 */6 * * * cd /app && python manage.py collect_scholarship_sources --due-only
```

**Option 2: Celery Beat** (if using Celery)

```python
# In celerybeat_schedule
{
    'collect-scholarship-sources': {
        'task': 'apps.opportunities.tasks.collect_due_scholarship_sources',
        'schedule': crontab(minute=0, hour='*/6'),
    },
}
```

**Option 3: Django Q** (if using Django Q)

```python
from django_q.tasks import schedule
from django_q.models import Schedule

schedule(
    'apps.opportunities.tasks.collect_due_scholarship_sources',
    schedule_type=Schedule.HOURLY,
    repeats=-1,
)
```

---

## Collection Results

### Success Output

```
Chevening Scholarships: SUCCEEDED; seen=1; created=1; updated=0; unchanged=0; duplicates=0; rejected=0
Erasmus Mundus Joint Masters: SUCCEEDED; seen=47; created=12; updated=5; unchanged=30; duplicates=0; rejected=0
Commonwealth Master's Scholarships: SUCCEEDED; seen=1; created=0; updated=1; unchanged=0; duplicates=0; rejected=0
```

### Status Types

- **RUNNING**: Collection in progress
- **SUCCEEDED**: All items processed successfully
- **PARTIAL**: Some items processed, some failed
- **FAILED**: Collection failed completely
- **CANCELLED**: Manually cancelled

### Metrics

- **seen**: Total items in feed
- **created**: New OpportunitySourceRecords
- **updated**: Existing records with changes
- **unchanged**: Existing records with no changes
- **flagged_duplicate**: Items matching existing public opportunities
- **rejected**: Items with validation errors

---

## Health Monitoring

### Reliability Status

Each source has a reliability status:

- **UNKNOWN**: Never collected
- **HEALTHY**: Recent successful collection
- **DEGRADED**: Some failures but recovering
- **FAILING**: Consistent failures
- **DISABLED**: Manually disabled

### Auto-Unpublishing

When a source becomes **DISABLED** or **inactive**:
- All linked scholarships/opportunities are automatically unpublished
- Prevents showing outdated or unreliable information

### Error Tracking

Each source tracks:
- `last_success_at`: Most recent successful collection
- `last_failure_at`: Most recent failed collection
- `last_error_code`: Error category
- `last_error_message`: Detailed error (admin-only)

### Common Error Codes

| Code | Meaning | Solution |
|------|---------|----------|
| `source_host_unavailable` | DNS lookup failed | Check domain, wait for recovery |
| `source_unreachable` | Connection failed | Check network, SSL certificate |
| `source_http_error` | HTTP 4xx/5xx | Check URL, permissions |
| `unsafe_source_url` | Not HTTPS or invalid | Update source URL |
| `invalid_rss_document` | XML parse error | Check feed validity |
| `invalid_json_document` | JSON parse error | Check API response |
| `too_many_source_records` | >200 items | Contact source admin, adjust feed |
| `robots_disallowed` | Blocked by robots.txt | Respect robots.txt, find alternative |

---

## Admin Verification Workflow

### Step 1: Review Collected Records

After collection, records are in **DISCOVERED** status:

```bash
# In Django Admin
OpportunitySourceRecords → Filter by: Verification Status = DISCOVERED
```

### Step 2: Verify Record

For each record:
1. Review title, description, deadline
2. Check official URL is valid
3. Verify eligibility information
4. Check for duplicates
5. Set verification_status = **VERIFIED**
6. Set verified_by = current admin
7. Set verified_at = now

### Step 3: Link to Scholarship

- If record is a confirmed scholarship → Link to `Scholarship`
- If record is a program reference → Leave unlinked (record_kind=PROGRAM_REFERENCE)

### Step 4: Publish

Once scholarship is linked and verified:
1. Set `is_published = True` on the Scholarship
2. Scholarship appears in public API

---

## Duplicate Detection

### Identity Fingerprint

Computed from: `normalized_title + normalized_organization`

Prevents:
- Same scholarship from different sources appearing twice
- Manual re-entry of collected scholarships

### Similarity Fingerprint

Computed from: `normalized_title`

Groups:
- Similar scholarships for review
- Potential duplicates with slight title variations

### Content Hash

Computed from: Full payload JSON

Detects:
- Changes to existing records
- When to trigger updates vs. skip unchanged

---

## Best Practices

### For Source Registration

✅ **Test before activating**: Collect once manually, review results
✅ **Start with known sources**: Use pre-configured sources first
✅ **Document configuration**: Comment on why specific field mappings chosen
✅ **Set appropriate intervals**: Weekly (168 hours) for most sources
✅ **Use facts for constants**: Don't re-fetch static information

### For Collection Scheduling

✅ **Use --due-only**: Only collect sources whose interval elapsed
✅ **Monitor health**: Check reliability_status regularly
✅ **Review errors**: Fix sources with consistent failures
✅ **Respect robots.txt**: Never override robots.txt blocks

### For Admin Review

✅ **Review daily**: Check DISCOVERED records daily
✅ **Verify before publishing**: Always manually verify new sources
✅ **Check duplicates**: Look for identity_fingerprint matches
✅ **Update existing**: Prefer updating over creating duplicates
✅ **Mark expired**: Set status=EXPIRED for old opportunities

---

## Adding New Sources

### Example: DAAD Scholarships

```python
# 1. Register source
source = OpportunitySource.objects.create(
    name="DAAD Scholarships Database",
    organization="DAAD",
    base_url="https://www2.daad.de/deutschland/stipendium/datenbank/en/",
    source_type="GOVERNMENT",
    collection_method="PERMITTED_HTML",
    collection_config={
        "target": "scholarship",
        "feed_url": "https://www2.daad.de/deutschland/stipendium/datenbank/en/",
        "html_title_contains": "DAAD",
        "facts": {
            "provider": "DAAD",
            "destination": "Germany",
            "provider_type": "GOVERNMENT",
        }
    },
    collection_interval_hours=168,
    is_active=False,
)

# 2. Test collection
python manage.py collect_scholarship_sources --source-id {source.id}

# 3. Review results
# Check OpportunitySourceRecords in admin

# 4. Activate if healthy
source.is_active = True
source.save()
```

### Example: University RSS Feed

```python
source = OpportunitySource.objects.create(
    name="MIT Scholarships",
    organization="Massachusetts Institute of Technology",
    base_url="https://sfs.mit.edu/scholarships/",
    source_type="UNIVERSITY",
    collection_method="RSS",
    collection_config={
        "target": "scholarship",
        "feed_url": "https://sfs.mit.edu/scholarships/feed/",
        "facts": {
            "provider": "MIT",
            "destination": "United States",
            "provider_type": "UNIVERSITY",
        }
    },
    collection_interval_hours=168,
    is_active=False,
)
```

---

## Troubleshooting

### "robots_disallowed" Error

**Cause**: Source blocks collection via robots.txt

**Solution**:
1. Check robots.txt: `curl https://example.org/robots.txt`
2. Look for `User-agent: GoferExamScholarshipCollector`
3. If blocked, contact source or find alternative endpoint
4. Respect robots.txt rules

### "source_unreachable" Error

**Cause**: Network connectivity issues

**Solutions**:
1. Check if site is down: `curl -I https://example.org/`
2. Verify DNS resolution: `nslookup example.org`
3. Check SSL certificate: `openssl s_client -connect example.org:443`
4. Wait and retry later

### "invalid_rss_document" Error

**Cause**: Feed XML is malformed

**Solutions**:
1. Test feed: https://validator.w3.org/feed/
2. Check for XML entities (XXE attempts)
3. Contact source admin
4. Try alternative feed format (JSON)

### "too_many_source_records" Error

**Cause**: Feed contains >200 items

**Solutions**:
1. Use paginated feed if available
2. Contact source for category-specific feeds
3. Adjust items_path to subset
4. Increase MAX_FEED_RECORDS (carefully)

### No Records Created

**Causes**:
1. Field mappings incorrect
2. All items rejected due to validation
3. All items flagged as duplicates

**Debug**:
```python
# Check collection run errors
run = CollectionRun.objects.filter(source=source).latest('started_at')
print(run.error_summary)
```

---

## Extending the Collector

### Supporting New Feed Formats

To add support for new formats (e.g., Atom, custom XML):

1. Add parser function in `scholarship_collector.py`
2. Update `_parse_feed()` to detect and route
3. Add tests for new format
4. Document in this guide

### Custom Field Extractors

To extract computed fields:

```python
# In _map_feed_item() after base mapping:
if config.get('custom_extractor') == 'calculate_stipend':
    if payload.get('monthly_amount') and payload.get('duration_months'):
        total = Decimal(payload['monthly_amount']) * int(payload['duration_months'])
        payload['total_stipend'] = str(total)
```

---

## Production Checklist

Before activating source collection in production:

- [ ] Review and register official sources
- [ ] Test each source with --source-id
- [ ] Review collected OpportunitySourceRecords
- [ ] Verify at least one record from each source
- [ ] Link verified records to Scholarships
- [ ] Publish verified Scholarships
- [ ] Set up scheduled collection (cron/Celery)
- [ ] Configure monitoring/alerting for failures
- [ ] Document custom source configurations
- [ ] Train admins on verification workflow

---

## Summary

✅ **Security-First**: HTTPS-only, robots.txt compliance, no bypass attempts
✅ **Flexible**: Supports RSS, JSON, HTML scraping
✅ **Reliable**: Health monitoring, automatic unpublishing
✅ **Maintainable**: Pre-configured sources, clear error messages
✅ **Admin-Friendly**: Verification workflow, duplicate detection
✅ **Production-Ready**: Used in existing deployment, battle-tested

**5 Pre-configured Sources** ready to activate
**3 Collection Methods** supported
**40+ Configurable Fields** for detailed mapping
**Security-focused** design prevents abuse

**Next Steps**:
1. Activate pre-configured sources
2. Test collection workflow
3. Train admins on verification
4. Add more official sources as needed
