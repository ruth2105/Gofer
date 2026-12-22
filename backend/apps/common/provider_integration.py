"""Safety checks and non-secret readiness facts for local provider testing."""

import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import validate_email

from apps.accounts.sms import is_valid_smshub_api_key

INTEGRATION_SETTINGS_MODULE = 'config.settings.integration'
BREVO_BACKEND = 'config.email_backends.brevo.BrevoEmailBackend'


def assert_safe_provider_integration_settings():
    if os.environ.get('DJANGO_SETTINGS_MODULE') != INTEGRATION_SETTINGS_MODULE:
        raise ImproperlyConfigured(
            'Use config.settings.integration for provider integration commands.'
        )

    databases = settings.DATABASES
    default_database = databases.get('default', {})
    if (
        len(databases) != 1
        or default_database.get('ENGINE') != 'django.db.backends.sqlite3'
        or default_database.get('NAME') != ':memory:'
    ):
        raise ImproperlyConfigured(
            'Provider integration requires a single in-memory SQLite database.'
        )

    if settings.EMAIL_BACKEND != BREVO_BACKEND:
        raise ImproperlyConfigured(
            'Provider integration requires the Brevo email backend.'
        )

    if settings.DEBUG is not True:
        raise ImproperlyConfigured(
            'Provider integration requires local debug settings.'
        )


def provider_readiness():
    brevo_key = settings.BREVO_API_KEY.strip()
    sender = settings.DEFAULT_FROM_EMAIL.strip()
    sender_is_valid = bool(
        sender
        and sender != 'webmaster@localhost'
        and 'YOUR_VERIFIED_DOMAIN' not in sender
    )
    if sender_is_valid:
        try:
            validate_email(sender)
        except ValidationError:
            sender_is_valid = False

    return {
        'brevo_api_key': bool(brevo_key and '\r' not in brevo_key and '\n' not in brevo_key),
        'brevo_sender': sender_is_valid,
        'smshub_api_key': is_valid_smshub_api_key(settings.SMSHUB_API_KEY.strip()),
    }


def all_providers_ready(readiness):
    return all(readiness.values())
