from django.apps import AppConfig


class StudentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.students'
    label = 'students'
    verbose_name = 'Student Profiles'

    def ready(self):
        """Import signal handlers when Django starts."""
        import apps.students.signals  # noqa: F401
