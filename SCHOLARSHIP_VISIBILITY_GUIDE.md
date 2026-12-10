# Scholarship Visibility Guide

The public API includes only published scholarships with unexpired deadlines
and current, verified official source evidence. A valid source record must be
available, verified by an admin, linked to an active source, and consistent
with the scholarship's deadline and official application or provider URL.

## Read-only diagnosis

After confirming access to the existing Render service, run:

```text
python manage.py diagnose_scholarships
```

On PostgreSQL this command sets the transaction to read-only and reports
aggregate counts. It does not print account data or modify records.

## Publication safety

Do not bulk-publish records, mark sources verified without review, or change
deadlines to make listings appear. An authorized admin should confirm the
provider's current official page, application URL, deadline, availability, and
eligibility before publishing each record. Expired opportunities must remain
hidden as open opportunities.

The legacy data-changing commands are disabled:

- `python fix_production_scholarships.py`
- `python manage.py fix_scholarship_visibility`

They now exit without changing the database.
