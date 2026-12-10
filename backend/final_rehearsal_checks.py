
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

from django.core.management import call_command

print("\n1. DJANGO SYSTEM CHECK")
call_command("check")

print("\n2. MIGRATION DRIFT CHECK")
call_command("makemigrations", check=True, dry_run=True)

print("\nALL CHECKS COMPLETED")
