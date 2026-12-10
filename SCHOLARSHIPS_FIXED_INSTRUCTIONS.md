# Scholarship Visibility Instructions (Retired)

This file previously recommended an unsafe script that published all records,
extended expired deadlines, and marked sources verified without checking official
evidence. Those instructions and the underlying data-changing command have been
removed.

Do not run `fix_production_scholarships.py` or
`manage.py fix_scholarship_visibility` to change production data. Both now fail
closed.

For read-only aggregate counts, use `python manage.py diagnose_scholarships` on
the existing Render service after access is available. Review every scholarship
against its official source and current deadline before an authorized admin
publishes it. No sample counts or scholarship records in this file represent
production data.
