"""Local provider-integration settings with an ephemeral database."""

import os

from decouple import config as env_config
from django.core.exceptions import ImproperlyConfigured

_SETTINGS_MODULE = 'config.settings.integration'
if os.environ.get('DJANGO_SETTINGS_MODULE') != _SETTINGS_MODULE:
    raise ImproperlyConfigured(
        'Provider integration requires DJANGO_SETTINGS_MODULE=config.settings.integration.'
    )
if env_config('DATABASE_URL', default='').strip():
    raise ImproperlyConfigured(
        'DATABASE_URL must be unset for provider integration testing.'
    )

from .test import *

DEBUG = True
ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    },
}
EMAIL_BACKEND = 'config.email_backends.brevo.BrevoEmailBackend'
GOFER_FRONTEND_URL = 'http://127.0.0.1:3000'
CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]
