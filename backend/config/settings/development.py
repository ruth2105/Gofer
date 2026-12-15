"""
Development settings for GOFER EXAM project.
"""

from .base import *
from decouple import config
from urllib.parse import parse_qs, unquote, urlparse

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True
LOCAL_SCHOLARSHIP_PREVIEW_ENABLED = True
AUTH_COOKIE_SECURE = False

ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1,testserver').split(',')

# Database
# DATABASE_URL takes precedence so the backend can use Neon or another hosted PostgreSQL.
database_url = config('DATABASE_URL', default='')

if database_url:
    database = urlparse(database_url)
    query = parse_qs(database.query)
    database_options = {}

    sslmode = query.get('sslmode', ['require'])[0]
    if sslmode:
        database_options['sslmode'] = sslmode

    channel_binding = query.get('channel_binding', [''])[0]
    if channel_binding:
        database_options['channel_binding'] = channel_binding

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': unquote(database.path.lstrip('/')),
            'USER': unquote(database.username or ''),
            'PASSWORD': unquote(database.password or ''),
            'HOST': database.hostname or '',
            'PORT': database.port or '5432',
            'CONN_MAX_AGE': 600,
            'OPTIONS': database_options,
        }
    }
else:
    # https://docs.djangoproject.com/en/5.0/ref/settings/#databases
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME', default='gofer_exam_db'),
            'USER': config('DB_USER', default='gofer_exam_user'),
            'PASSWORD': config('DB_PASSWORD', default='postgres'),
            'HOST': config('DB_HOST', default='localhost'),
            'PORT': config('DB_PORT', default='5432'),
        }
    }

# CORS Settings for Development
CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]

CORS_ALLOW_CREDENTIALS = True

# CSRF Settings for Development
# Allow frontend on localhost:3000 to send CSRF-protected requests
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]

# Debug toolbar middleware is enabled only when the diagnostic URL stack is active.
# The toolbar is intentionally absent from test request middleware to avoid
# rendering toolbar URLs when Django sets DEBUG=False during test setup.

# Debug toolbar configuration
INTERNAL_IPS = [
    '127.0.0.1',
    'localhost',
]

# Email backend for development (prints to console unless explicitly configured)
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.console.EmailBackend',
)

# Disable password validation for easier development
AUTH_PASSWORD_VALIDATORS = []
