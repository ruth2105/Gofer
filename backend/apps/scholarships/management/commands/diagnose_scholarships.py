"""Read-only scholarship visibility diagnostics."""

from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Exists, OuterRef

from apps.opportunities.models import OpportunitySourceRecord
from apps.scholarships.models import Scholarship
from apps.scholarships.services.matching import (
    get_current_scholarships,
    get_public_scholarships,
)


class Command(BaseCommand):
    help = "Report read-only scholarship visibility counts."

    def handle(self, *args, **options):
        if connection.vendor not in ("postgresql", "sqlite"):
            raise CommandError(
                "Scholarship diagnostics support PostgreSQL and SQLite only."
            )

        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
            self.report_counts()

    def report_counts(self):
        today = date.today()
        published = Scholarship.objects.filter(is_published=True)
        candidates = published.filter(application_deadline__gte=today)
        source_records = OpportunitySourceRecord.objects.filter(
            scholarship_id=OuterRef("pk")
        )
        public_scholarships = get_public_scholarships()
        without_source = candidates.filter(~Exists(source_records)).count()
        with_invalid_source = candidates.filter(
            Exists(source_records)
        ).exclude(
            pk__in=public_scholarships.values("pk")
        ).count()

        counts = (
            ("Total", Scholarship.objects.count()),
            ("Published", published.count()),
            ("Open status", Scholarship.objects.filter(status="OPEN").count()),
            (
                "Expired",
                Scholarship.objects.filter(application_deadline__lt=today).count(),
            ),
            ("Published with expired deadline", published.filter(
                application_deadline__lt=today
            ).count()),
            ("Public API eligible", public_scholarships.count()),
            ("Currently open and public", get_current_scholarships().count()),
            ("Featured and public", public_scholarships.filter(
                is_featured=True
            ).count()),
            ("Published/unexpired with no source record", without_source),
            ("Published/unexpired with invalid source record", with_invalid_source),
        )

        self.stdout.write(f"Diagnostic date: {today.isoformat()}")
        for label, count in counts:
            self.stdout.write(f"{label}: {count}")
