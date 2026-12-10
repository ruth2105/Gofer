# Scholarship Visibility: Safe Next Steps

The prior instructions to bulk-publish scholarships, extend deadlines, or mark
source records verified were unsafe. Do not follow them. The legacy fix commands
now fail closed and make no database changes.

Use the read-only diagnostic only after confirming the Render service and database:

```text
python manage.py diagnose_scholarships
```

The diagnostic reports aggregate counts and runs in a read-only PostgreSQL
transaction. It does not publish records, change deadlines, or verify sources.

For any individual scholarship, an authorized reviewer must confirm the official
source, deadline, availability, and eligibility before publishing it. Expired
deadlines must not be extended without official confirmation. Confirm a recoverable
backup and review any proposed migration before production changes.
