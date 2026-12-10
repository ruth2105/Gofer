
import os
import getpass

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.development"

from django.conf import settings

settings.DATABASES["default"] = {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": "gofere_backup_rehearsal_20261126",
    "USER": "postgres",
    "PASSWORD": getpass.getpass("Local rehearsal DB password: "),
    "HOST": "127.0.0.1",
    "PORT": "5432",
}

import django
django.setup()

from django.db import connection

tables = [
    "accounts_securityauditevent",
    "student_education",
    "student_skills",
    "student_work_experience",
]

with connection.cursor() as cursor:
    cursor.execute("SELECT current_database()")
    print("DATABASE:", cursor.fetchone()[0])

    cursor.execute("""
        SELECT app, name
        FROM django_migrations
        WHERE (app, name) IN (
            ('accounts','0003_securityauditevent'),
            ('opportunities','0005_opportunity_documents_required_and_more'),
            ('opportunities','0006_opportunity_management_mvp'),
            ('scholarships','0004_opportunity_management_mvp'),
            ('students','0003_education_skill_workexperience')
        )
    """)
    migrations = cursor.fetchall()
    print("\nMIGRATIONS:", len(migrations), "/ 5")

    cursor.execute("""
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
    """)
    existing = {r[0] for r in cursor.fetchall()}

    print("\nNEW TABLES:")
    for table in tables:
        print(("PASS " if table in existing else "MISSING ") + table)

    for table in ["users", "opportunities", "scholarships",
                  "student_profiles", "applications"]:
        cursor.execute(f'SELECT COUNT(*) FROM "{table}"')
        print(f"{table}: {cursor.fetchone()[0]}")
