"""Fail-closed replacement for the unsafe legacy visibility fixer."""

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Disabled: scholarship publication and deadlines require manual review."

    def handle(self, *args, **options):
        raise CommandError(
            "This command is disabled because it previously changed publication, "
            "deadlines, and source verification without evidence. Use "
            "'diagnose_scholarships' for read-only counts and review each source "
            "before making any publication decision."
        )
