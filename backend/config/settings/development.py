"""
Development settings for GOFER EXAM project.
"""

from .base import *
from decouple import config

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True
LOCAL_SCHOLARSHIP_PREVIEW_ENABLED = True
AUTH_COOKIE_SECURE = False

ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1,testserver').split(',')

# Database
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
