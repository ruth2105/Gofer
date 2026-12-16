import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.core.validators import validate_email
from django.db import transaction


EMAIL_ENV = 'GOFER_INITIAL_ADMIN_EMAIL'
PASSWORD_ENV = 'GOFER_INITIAL_ADMIN_PASSWORD'
MIN_PASSWORD_LENGTH = 16


class Command(BaseCommand):
    help = 'Create the first superuser from one-time Render environment variables.'

    def handle(self, *args, **options):
        email = os.environ.get(EMAIL_ENV, '').strip()
        password = os.environ.get(PASSWORD_ENV, '')

        if not email and not password:
            self.stdout.write('Initial admin bootstrap is not configured; skipped.')
            return
        if not email or not password:
            self.stderr.write(self.style.ERROR(
                f'Initial admin bootstrap skipped: set both {EMAIL_ENV} and '
                f'{PASSWORD_ENV}, or unset both.'
            ))
            return

        try:
            validate_email(email)
        except ValidationError:
            self.stderr.write(self.style.ERROR(
                'Initial admin bootstrap skipped: the email address is invalid.'
            ))
            return

        if len(password) < MIN_PASSWORD_LENGTH:
            self.stderr.write(self.style.ERROR(
                'Initial admin bootstrap skipped: the password must be at least '
                '16 characters.'
            ))
            return

        User = get_user_model()
        try:
            validate_password(password, user=User(email=email))
        except ValidationError:
            self.stderr.write(self.style.ERROR(
                'Initial admin bootstrap skipped: the password does not meet '
                'configured password validation.'
            ))
            return

        normalized_email = email.lower()
        with transaction.atomic():
            if User.objects.filter(
                is_active=True,
                is_staff=True,
                is_superuser=True,
            ).exists():
                self.stdout.write(
                    'An active superuser already exists; bootstrap skipped.'
                )
                return

            if User.objects.filter(email__iexact=normalized_email).exists():
                self.stderr.write(self.style.ERROR(
                    'Initial admin bootstrap skipped: the email already belongs '
                    'to an existing account; choose another address.'
                ))
                return

            User.objects.create_superuser(
                email=normalized_email,
                password=password,
            )

        self.stdout.write('Initial superuser created.')
