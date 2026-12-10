# Scholarship API: Safe Diagnosis Only

There is no safe one-command production fix. The former script changed
publication status, deadlines, and source-verification records in bulk without
official evidence. It has been disabled.

After Render dashboard access is available, the only provided command is
read-only:

```text
python manage.py diagnose_scholarships
```

It reports counts; it does not create scholarship data or make listings visible.
If the database contains no currently valid, verified records, an authorized
admin must review official provider sources and decide whether any individual
record can be published. Never extend a deadline without confirmation from the
official provider.
